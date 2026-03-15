"""Generate session summaries using LLM."""

import json
from datetime import datetime

from loguru import logger


class SessionSummarizer:
    """Summarize a conversation session for episodic memory."""

    SUMMARY_PROMPT = """请总结以下孩子和小溪(AI学习伙伴)的对话。

对话内容:
{conversation}

请用JSON格式输出以下信息:
{{
  "summary": "一两句话的会话摘要",
  "topics": ["讨论的主题列表，如 '数学-分数', '聊天-学校生活'"],
  "mood": "孩子的整体情绪: happy/neutral/sad/frustrated/excited",
  "key_moments": ["重要时刻，如 '孩子说考试考了95分'"],
  "learning_points": ["本次学到的知识点"],
  "difficulties": ["遇到的困难或薄弱环节"]
}}

请输出JSON:"""

    def __init__(self, llm_service):
        self.llm = llm_service

    async def summarize(
        self, turns: list[dict], started_at: datetime
    ) -> dict:
        """Generate a summary of a conversation session."""
        if not turns:
            return {
                "summary": "没有实质性对话",
                "topics": [],
                "mood": "neutral",
                "started_at": started_at,
                "duration_seconds": 0,
                "key_moments": [],
                "learning_points": [],
                "difficulties": [],
            }

        conversation = "\n".join(
            f"{'孩子' if t['role'] == 'user' else '小溪'}: {t['content']}"
            for t in turns
        )

        prompt = self.SUMMARY_PROMPT.format(conversation=conversation)

        try:
            raw = await self.llm.extract_json(prompt)
            raw = raw.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
            result = json.loads(raw)

            # Calculate duration
            ended_at = datetime.now()
            duration = int((ended_at - started_at).total_seconds())

            result["started_at"] = started_at
            result["duration_seconds"] = duration

            logger.info(f"Session summary generated: {result.get('summary', '')[:80]}")
            return result

        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Session summarization failed: {e}")
            return {
                "summary": f"对话了{len(turns)}轮",
                "topics": [],
                "mood": "neutral",
                "started_at": started_at,
                "duration_seconds": 0,
                "key_moments": [],
                "learning_points": [],
                "difficulties": [],
            }
