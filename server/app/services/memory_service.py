"""
Three-layer memory system for SmartStudy.

Layer 1: Working Memory (Redis) - current session conversation turns
Layer 2: Episodic Memory (PostgreSQL) - session summaries
Layer 3: Semantic Memory (PostgreSQL + Qdrant) - long-term facts about child
"""

import json
import uuid
from datetime import datetime, timedelta
from typing import Optional

import redis.asyncio as aioredis
from loguru import logger

from app.config import get_settings


class MemoryService:
    """Manages three-layer memory for each child."""

    def __init__(self, redis_client: aioredis.Redis, db_session, llm_service):
        self.redis = redis_client
        self.db = db_session
        self.llm = llm_service
        self.settings = get_settings()

    # =========================================================================
    # Layer 1: Working Memory (Redis)
    # =========================================================================

    async def add_turn(self, session_id: str, role: str, content: str):
        """Add a conversation turn to working memory."""
        turn = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
        }
        key = f"session:{session_id}:turns"
        await self.redis.rpush(key, json.dumps(turn, ensure_ascii=False))
        # Keep only the most recent N turns
        await self.redis.ltrim(key, -self.settings.memory_max_working_turns * 2, -1)
        # Set expiry (24 hours)
        await self.redis.expire(key, 86400)

    async def get_recent_turns(
        self, session_id: str, limit: Optional[int] = None
    ) -> list[dict]:
        """Get recent conversation turns from working memory."""
        key = f"session:{session_id}:turns"
        limit = limit or self.settings.memory_max_working_turns
        raw = await self.redis.lrange(key, -limit * 2, -1)
        return [json.loads(t) for t in raw]

    async def get_all_turns(self, session_id: str) -> list[dict]:
        """Get all turns for a session."""
        key = f"session:{session_id}:turns"
        raw = await self.redis.lrange(key, 0, -1)
        return [json.loads(t) for t in raw]

    async def clear_session(self, session_id: str):
        """Clear working memory for a session."""
        key = f"session:{session_id}:turns"
        await self.redis.delete(key)

    # =========================================================================
    # Layer 2: Episodic Memory (Session Summaries)
    # =========================================================================

    async def get_recent_summaries(
        self, child_id: str, limit: int = 3
    ) -> list[dict]:
        """Get recent session summaries for a child."""
        result = await self.db.execute(
            """
            SELECT summary, topics, mood, started_at, key_moments, learning_points
            FROM session_summary
            WHERE child_id = :child_id
            ORDER BY started_at DESC
            LIMIT :limit
            """,
            {"child_id": child_id, "limit": limit},
        )
        rows = result.fetchall()
        return [
            {
                "summary": r.summary,
                "topics": r.topics,
                "mood": r.mood,
                "date": r.started_at.isoformat() if r.started_at else None,
                "key_moments": r.key_moments,
                "learning_points": r.learning_points,
            }
            for r in rows
        ]

    async def save_session_summary(
        self, child_id: str, session_id: str, summary: dict
    ):
        """Save a session summary to episodic memory."""
        await self.db.execute(
            """
            INSERT INTO session_summary
                (id, child_id, session_id, started_at, ended_at,
                 duration_seconds, summary, topics, mood,
                 key_moments, learning_points, difficulties)
            VALUES
                (:id, :child_id, :session_id, :started_at, :ended_at,
                 :duration, :summary, :topics, :mood,
                 :key_moments, :learning_points, :difficulties)
            """,
            {
                "id": str(uuid.uuid4()),
                "child_id": child_id,
                "session_id": session_id,
                "started_at": summary.get("started_at"),
                "ended_at": datetime.now(),
                "duration": summary.get("duration_seconds", 0),
                "summary": summary.get("summary", ""),
                "topics": json.dumps(summary.get("topics", []), ensure_ascii=False),
                "mood": summary.get("mood", "neutral"),
                "key_moments": json.dumps(summary.get("key_moments", []), ensure_ascii=False),
                "learning_points": json.dumps(summary.get("learning_points", []), ensure_ascii=False),
                "difficulties": json.dumps(summary.get("difficulties", []), ensure_ascii=False),
            },
        )
        await self.db.commit()

    # =========================================================================
    # Layer 3: Semantic Memory (Long-term facts)
    # =========================================================================

    async def get_child_profile(self, child_id: str) -> Optional[dict]:
        """Get child's basic profile."""
        result = await self.db.execute(
            "SELECT * FROM child_profile WHERE id = :id",
            {"id": child_id},
        )
        row = result.fetchone()
        if not row:
            return None
        return {
            "name": row.name,
            "nickname": row.nickname or row.name,
            "age": row.age,
            "grade": row.grade,
            "school": row.school,
        }

    async def get_long_term_memories(
        self, child_id: str, category: Optional[str] = None, limit: int = 20
    ) -> list[dict]:
        """Get long-term memories for a child, optionally filtered by category."""
        query = """
            SELECT key, value, category, confidence, mention_count, last_confirmed_at
            FROM long_term_memory
            WHERE child_id = :child_id
            AND category != 'archived'
        """
        params = {"child_id": child_id, "limit": limit}
        if category:
            query += " AND category = :category"
            params["category"] = category
        query += " ORDER BY confidence DESC, mention_count DESC LIMIT :limit"

        result = await self.db.execute(query, params)
        return [
            {
                "key": r.key,
                "value": r.value,
                "category": r.category,
                "confidence": r.confidence,
                "mentions": r.mention_count,
            }
            for r in result.fetchall()
        ]

    async def upsert_memory(self, child_id: str, memory: dict):
        """Insert or update a long-term memory entry."""
        existing = await self.db.execute(
            """
            SELECT id, mention_count, confidence
            FROM long_term_memory
            WHERE child_id = :child_id AND key = :key AND category = :category
            """,
            {
                "child_id": child_id,
                "key": memory["key"],
                "category": memory["category"],
            },
        )
        row = existing.fetchone()

        if row:
            # Reinforce existing memory
            await self.db.execute(
                """
                UPDATE long_term_memory
                SET value = :value,
                    confidence = LEAST(confidence * 1.2, 1.0),
                    mention_count = mention_count + 1,
                    last_confirmed_at = NOW()
                WHERE id = :id
                """,
                {"id": str(row.id), "value": memory["value"]},
            )
        else:
            # Insert new memory
            await self.db.execute(
                """
                INSERT INTO long_term_memory
                    (id, child_id, category, key, value, confidence, source)
                VALUES
                    (:id, :child_id, :category, :key, :value, :confidence, :source)
                """,
                {
                    "id": str(uuid.uuid4()),
                    "child_id": child_id,
                    "category": memory["category"],
                    "key": memory["key"],
                    "value": memory["value"],
                    "confidence": memory.get("confidence", 1.0),
                    "source": memory.get("source"),
                },
            )
        await self.db.commit()

    async def get_learning_progress(
        self, child_id: str, subject: Optional[str] = None
    ) -> list[dict]:
        """Get learning progress for a child."""
        query = """
            SELECT subject, knowledge_point, mastery_level,
                   attempt_count, correct_count, next_review_at
            FROM learning_progress
            WHERE child_id = :child_id
        """
        params = {"child_id": child_id}
        if subject:
            query += " AND subject = :subject"
            params["subject"] = subject
        query += " ORDER BY mastery_level ASC LIMIT 20"

        result = await self.db.execute(query, params)
        return [
            {
                "subject": r.subject,
                "knowledge_point": r.knowledge_point,
                "mastery": r.mastery_level,
                "attempts": r.attempt_count,
                "correct": r.correct_count,
                "next_review": r.next_review_at.isoformat() if r.next_review_at else None,
            }
            for r in result.fetchall()
        ]

    # =========================================================================
    # Memory Lifecycle
    # =========================================================================

    async def build_memory_context(self, child_id: str, session_id: str, query: str) -> str:
        """Build full memory context for prompt injection."""
        parts = []

        # 1. Child profile
        profile = await self.get_child_profile(child_id)
        if profile:
            parts.append(f"## 关于这个孩子\n"
                         f"{profile['nickname']} ({profile['age']}岁，{profile['grade']}年级)")
            if profile.get("school"):
                parts.append(f"学校: {profile['school']}")

        # 2. Long-term memories
        memories = await self.get_long_term_memories(child_id, limit=10)
        if memories:
            parts.append("\n## 小溪记得的事")
            for m in memories:
                parts.append(f"- [{m['category']}] {m['key']}: {m['value']}")

        # 3. Recent session summaries
        summaries = await self.get_recent_summaries(child_id, limit=2)
        if summaries:
            parts.append("\n## 最近的互动")
            for s in summaries:
                parts.append(f"- {s['date']}: {s['summary']}")

        # 4. Learning progress (weak points)
        progress = await self.get_learning_progress(child_id)
        weak = [p for p in progress if p["mastery"] < 0.6]
        if weak:
            parts.append("\n## 需要加强的知识点")
            for p in weak:
                parts.append(
                    f"- {p['subject']}/{p['knowledge_point']}: "
                    f"掌握度 {p['mastery']:.0%}"
                )

        # 5. Due for review
        due = [
            p for p in progress
            if p.get("next_review") and p["next_review"] <= datetime.now().isoformat()
        ]
        if due:
            parts.append("\n## 今天可以复习")
            for p in due:
                parts.append(f"- {p['subject']}/{p['knowledge_point']}")

        # 6. Recent conversation turns (from working memory)
        turns = await self.get_recent_turns(session_id, limit=6)
        if turns:
            parts.append("\n## 今天的对话")
            for t in turns:
                role = "孩子" if t["role"] == "user" else "小溪"
                parts.append(f"{role}: {t['content']}")

        return "\n".join(parts)

    async def decay_stale_memories(self):
        """Decay memories not confirmed recently. Run daily."""
        threshold_days = self.settings.memory_decay_interval_days
        factor = self.settings.memory_decay_factor
        archive_threshold = self.settings.memory_archive_threshold

        await self.db.execute(
            f"""
            UPDATE long_term_memory
            SET confidence = confidence * :factor
            WHERE last_confirmed_at < NOW() - INTERVAL '{threshold_days} days'
            AND confidence > :threshold
            AND category != 'archived'
            """,
            {"factor": factor, "threshold": archive_threshold},
        )
        # Archive very low confidence memories
        await self.db.execute(
            """
            UPDATE long_term_memory
            SET category = 'archived'
            WHERE confidence < :threshold
            AND category != 'archived'
            """,
            {"threshold": archive_threshold},
        )
        await self.db.commit()
        logger.info("Memory decay completed")
