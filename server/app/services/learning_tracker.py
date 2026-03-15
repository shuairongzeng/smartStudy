"""Track learning progress with spaced repetition (SM-2 simplified)."""

import uuid
from datetime import datetime, timedelta
from typing import Optional

from loguru import logger


class LearningTracker:
    """Tracks knowledge mastery and schedules reviews."""

    def __init__(self, db_session):
        self.db = db_session

    async def record_attempt(
        self,
        child_id: str,
        subject: str,
        knowledge_point: str,
        correct: bool,
    ):
        """Record a learning attempt and update mastery level."""
        existing = await self.db.execute(
            """
            SELECT id, mastery_level, attempt_count, correct_count
            FROM learning_progress
            WHERE child_id = :child_id
            AND subject = :subject
            AND knowledge_point = :kp
            """,
            {"child_id": child_id, "subject": subject, "kp": knowledge_point},
        )
        row = existing.fetchone()

        if row:
            new_attempt = row.attempt_count + 1
            new_correct = row.correct_count + (1 if correct else 0)
            new_mastery = self._calculate_mastery(
                row.mastery_level, correct, new_attempt
            )
            next_review = self._calculate_next_review(new_mastery, new_attempt)

            await self.db.execute(
                """
                UPDATE learning_progress
                SET mastery_level = :mastery,
                    attempt_count = :attempts,
                    correct_count = :correct,
                    last_practiced_at = NOW(),
                    next_review_at = :next_review
                WHERE id = :id
                """,
                {
                    "id": str(row.id),
                    "mastery": new_mastery,
                    "attempts": new_attempt,
                    "correct": new_correct,
                    "next_review": next_review,
                },
            )
        else:
            mastery = 0.3 if correct else 0.1
            next_review = self._calculate_next_review(mastery, 1)
            await self.db.execute(
                """
                INSERT INTO learning_progress
                    (id, child_id, subject, knowledge_point, mastery_level,
                     attempt_count, correct_count, last_practiced_at, next_review_at)
                VALUES
                    (:id, :child_id, :subject, :kp, :mastery,
                     1, :correct, NOW(), :next_review)
                """,
                {
                    "id": str(uuid.uuid4()),
                    "child_id": child_id,
                    "subject": subject,
                    "kp": knowledge_point,
                    "mastery": mastery,
                    "correct": 1 if correct else 0,
                    "next_review": next_review,
                },
            )

        await self.db.commit()
        logger.info(
            f"Learning attempt recorded: {subject}/{knowledge_point} "
            f"correct={correct}"
        )

    def _calculate_mastery(
        self, current: float, correct: bool, total_attempts: int
    ) -> float:
        """Update mastery level based on attempt result."""
        if correct:
            # Increase mastery, diminishing returns
            delta = (1.0 - current) * 0.2
            return min(current + delta, 1.0)
        else:
            # Decrease mastery
            delta = current * 0.15
            return max(current - delta, 0.0)

    def _calculate_next_review(
        self, mastery: float, attempt_count: int
    ) -> datetime:
        """Calculate next review time using simplified SM-2."""
        if mastery < 0.3:
            interval = timedelta(hours=4)
        elif mastery < 0.5:
            interval = timedelta(days=1)
        elif mastery < 0.7:
            interval = timedelta(days=3)
        elif mastery < 0.85:
            interval = timedelta(days=7)
        else:
            # Well mastered: progressively longer intervals
            multiplier = min(attempt_count, 6)
            interval = timedelta(days=7 * multiplier)

        return datetime.now() + interval

    async def get_due_reviews(self, child_id: str) -> list[dict]:
        """Get knowledge points due for review today."""
        result = await self.db.execute(
            """
            SELECT subject, knowledge_point, mastery_level, last_practiced_at
            FROM learning_progress
            WHERE child_id = :child_id
            AND next_review_at <= NOW()
            ORDER BY mastery_level ASC
            LIMIT 5
            """,
            {"child_id": child_id},
        )
        return [
            {
                "subject": r.subject,
                "knowledge_point": r.knowledge_point,
                "mastery": r.mastery_level,
                "last_practiced": r.last_practiced_at.isoformat()
                if r.last_practiced_at
                else None,
            }
            for r in result.fetchall()
        ]

    async def get_weak_points(
        self, child_id: str, subject: Optional[str] = None
    ) -> list[dict]:
        """Get knowledge points with low mastery."""
        query = """
            SELECT subject, knowledge_point, mastery_level, attempt_count
            FROM learning_progress
            WHERE child_id = :child_id AND mastery_level < 0.6
        """
        params = {"child_id": child_id}
        if subject:
            query += " AND subject = :subject"
            params["subject"] = subject
        query += " ORDER BY mastery_level ASC LIMIT 10"

        result = await self.db.execute(query, params)
        return [
            {
                "subject": r.subject,
                "knowledge_point": r.knowledge_point,
                "mastery": r.mastery_level,
                "attempts": r.attempt_count,
            }
            for r in result.fetchall()
        ]
