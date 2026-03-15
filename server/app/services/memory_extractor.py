"""Extract memories from conversation turns using LLM."""

import json
from typing import Optional

from loguru import logger


class MemoryExtractor:
    """Use LLM to extract memorable facts from conversations."""

    EXTRACTION_PROMPT = """分析以下孩子和小溪(AI学习伙伴)的对话，提取值得长期记住的信息。

只提取明确提到的事实，不要猜测。

对话:
{conversation}

请提取以下类型的记忆 (如果有):
- preference: 孩子的喜好/偏好 (喜欢的动物、颜色、食物、游戏等)
- social: 朋友/家人/宠物信息 (名字、关系)
- event: 重要事件 (考试、生日、比赛、旅行等)
- strength: 擅长的知识领域/能力
- weakness: 薄弱的知识领域/困难
- emotion: 重要情感事件 (开心/难过的原因)

输出严格JSON格式，每条记忆包含 category, key, value 三个字段。
没有值得记忆的信息则返回空数组 []。

示例输出:
[
  {{"category": "preference", "key": "favorite_animal", "value": "最喜欢恐龙，尤其是霸王龙"}},
  {{"category": "social", "key": "best_friend", "value": "最好的朋友叫小红，同班同学"}}
]

请输出JSON:"""

    def __init__(self, llm_service):
        self.llm = llm_service

    async def extract_from_turns(
        self, turns: list[dict], session_id: Optional[str] = None
    ) -> list[dict]:
        """Extract memories from a list of conversation turns."""
        if not turns:
            return []

        # Format conversation
        conversation = "\n".join(
            f"{'孩子' if t['role'] == 'user' else '小溪'}: {t['content']}"
            for t in turns
        )

        prompt = self.EXTRACTION_PROMPT.format(conversation=conversation)

        try:
            raw = await self.llm.extract_json(prompt)
            # Parse JSON from response (handle markdown code blocks)
            raw = raw.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
            memories = json.loads(raw)

            # Validate and add source
            valid = []
            for m in memories:
                if all(k in m for k in ("category", "key", "value")):
                    m["source"] = session_id
                    valid.append(m)

            logger.info(f"Extracted {len(valid)} memories from conversation")
            return valid

        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Memory extraction failed: {e}")
            return []
