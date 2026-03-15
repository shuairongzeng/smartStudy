"""SmartStudy Backend - FastAPI Application."""

from contextlib import asynccontextmanager
from typing import Optional

import redis.asyncio as aioredis
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.config import get_settings
from app.orchestrator.session_orchestrator import SessionOrchestrator
from app.services.llm_service import LLMService
from app.services.memory_extractor import MemoryExtractor
from app.services.memory_service import MemoryService
from app.services.session_summarizer import SessionSummarizer
from app.services.tts_service import TTSService

# Global service instances
_orchestrator: Optional[SessionOrchestrator] = None
_tts: Optional[TTSService] = None
_redis: Optional[aioredis.Redis] = None


def get_orchestrator() -> SessionOrchestrator:
    assert _orchestrator is not None, "Orchestrator not initialized"
    return _orchestrator


def get_tts() -> TTSService:
    assert _tts is not None, "TTS not initialized"
    return _tts


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and cleanup services."""
    global _orchestrator, _tts, _redis

    settings = get_settings()
    logger.info(f"Starting {settings.app_name}...")

    # Initialize Redis
    _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    logger.info("Redis connected")

    # Initialize services
    llm = LLMService()
    _tts = TTSService()
    extractor = MemoryExtractor(llm)
    summarizer = SessionSummarizer(llm)

    # Memory service (DB session placeholder - use proper async session in production)
    memory = MemoryService(
        redis_client=_redis,
        db_session=None,  # TODO: inject async SQLAlchemy session
        llm_service=llm,
    )

    # Session orchestrator
    _orchestrator = SessionOrchestrator(
        llm=llm,
        tts=_tts,
        memory=memory,
        extractor=extractor,
        summarizer=summarizer,
    )

    logger.info(f"{settings.app_name} started successfully")
    logger.info(f"LLM: {settings.llm_base_url} ({settings.llm_model})")
    logger.info(f"TTS: {settings.tts_provider}")

    yield

    # Cleanup
    if _redis:
        await _redis.close()
    logger.info("Shutdown complete")


# Create FastAPI app
app = FastAPI(
    title="SmartStudy API",
    description="儿童AI学习陪伴助手 - 小溪",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS (allow Flutter app to connect)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to your app's domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
from app.api.routes import chat, session, parent, websocket

app.include_router(chat.router)
app.include_router(session.router)
app.include_router(parent.router)
app.include_router(websocket.router)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": "smartstudy"}


@app.get("/")
async def root():
    return {
        "name": "SmartStudy API",
        "version": "0.1.0",
        "description": "小溪 - 儿童AI学习陪伴助手",
    }
