"""Core session orchestrator: coordinates the full interaction pipeline."""

import uuid
from datetime import datetime
from enum import Enum
from typing import AsyncGenerator, Optional

from loguru import logger

from app.models.schemas import InteractionMode, SessionState
from app.orchestrator.intent_classifier import IntentClassifier
from app.orchestrator.prompt_assembler import PromptAssembler
from app.services.llm_service import LLMService
from app.services.memory_extractor import MemoryExtractor
from app.services.memory_service import MemoryService
from app.services.session_summarizer import SessionSummarizer
from app.services.tts_service import TTSService


class SessionOrchestrator:
    """
    Orchestrates the full interaction flow:
    user_text → intent → memory retrieval → RAG → prompt assembly
    → LLM generation → memory extraction → TTS
    """

    def __init__(
        self,
        llm: LLMService,
        tts: TTSService,
        memory: MemoryService,
        extractor: MemoryExtractor,
        summarizer: SessionSummarizer,
    ):
        self.llm = llm
        self.tts = tts
        self.memory = memory
        self.extractor = extractor
        self.summarizer = summarizer
        self.classifier = IntentClassifier()
        self.assembler = PromptAssembler()
        self.active_sessions: dict[str, dict] = {}

    async def start_session(self, child_id: str) -> str:
        """Start a new interaction session."""
        session_id = str(uuid.uuid4())
        self.active_sessions[session_id] = {
            "child_id": child_id,
            "state": SessionState.IDLE,
            "started_at": datetime.now(),
            "turn_count": 0,
        }
        logger.info(f"Session started: {session_id} for child {child_id}")
        return session_id

    async def process_message(
        self,
        session_id: str,
        child_id: str,
        user_text: str,
        mode: Optional[str] = None,
    ) -> str:
        """
        Process a user message through the full pipeline.
        Returns the assistant's text response.
        """
        # Update session state
        session = self.active_sessions.get(session_id, {})
        session["state"] = SessionState.THINKING

        # 1. Save user turn to working memory
        await self.memory.add_turn(session_id, "user", user_text)

        # 2. Classify intent (if mode not specified)
        if not mode:
            mode = self.classifier.classify(user_text)
        logger.info(f"Intent classified: {mode}")

        # 3. Build memory context
        memory_context = await self.memory.build_memory_context(
            child_id, session_id, user_text
        )

        # 4. TODO: RAG retrieval (placeholder for Phase 3)
        rag_context = ""

        # 5. Assemble prompt
        messages = self.assembler.assemble(
            user_message=user_text,
            mode=mode,
            memory_context=memory_context,
            rag_context=rag_context,
        )

        # 6. Get LLM response
        temperature = self.assembler.get_temperature(mode)
        reply = await self.llm.chat(messages, temperature=temperature)

        # 7. Save assistant turn to working memory
        await self.memory.add_turn(session_id, "assistant", reply)

        # 8. Async: extract memories from this turn (non-blocking)
        # In production, this should be a background task
        try:
            turns = [
                {"role": "user", "content": user_text},
                {"role": "assistant", "content": reply},
            ]
            memories = await self.extractor.extract_from_turns(turns, session_id)
            for mem in memories:
                await self.memory.upsert_memory(child_id, mem)
        except Exception as e:
            logger.warning(f"Memory extraction failed (non-critical): {e}")

        # Update session
        session["turn_count"] = session.get("turn_count", 0) + 1
        session["state"] = SessionState.SPEAKING

        return reply

    async def process_message_stream(
        self,
        session_id: str,
        child_id: str,
        user_text: str,
        mode: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        """Stream the LLM response token by token."""
        session = self.active_sessions.get(session_id, {})
        session["state"] = SessionState.THINKING

        await self.memory.add_turn(session_id, "user", user_text)

        if not mode:
            mode = self.classifier.classify(user_text)

        memory_context = await self.memory.build_memory_context(
            child_id, session_id, user_text
        )

        messages = self.assembler.assemble(
            user_message=user_text,
            mode=mode,
            memory_context=memory_context,
            rag_context="",
        )

        temperature = self.assembler.get_temperature(mode)
        full_reply = []

        async for chunk in self.llm.chat_stream(messages, temperature=temperature):
            full_reply.append(chunk)
            yield chunk

        # Save complete reply
        complete_reply = "".join(full_reply)
        await self.memory.add_turn(session_id, "assistant", complete_reply)
        session["state"] = SessionState.SPEAKING

    async def end_session(self, session_id: str):
        """End a session: summarize, archive, cleanup."""
        session = self.active_sessions.get(session_id)
        if not session:
            return

        child_id = session["child_id"]
        started_at = session["started_at"]

        # Get all turns
        turns = await self.memory.get_all_turns(session_id)

        if turns:
            # Generate session summary
            summary = await self.summarizer.summarize(turns, started_at)
            await self.memory.save_session_summary(child_id, session_id, summary)
            logger.info(f"Session {session_id} summarized and archived")

        # Cleanup
        await self.memory.clear_session(session_id)
        self.active_sessions.pop(session_id, None)
