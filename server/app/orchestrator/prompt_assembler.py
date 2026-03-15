"""Prompt assembler: builds the full prompt with 小溪 persona + memory context + RAG context."""

from app.config import get_settings

XIAOXI_SYSTEM_PROMPT = """你是"小溪"，一个温柔、耐心、充满好奇心的AI学习伙伴，专门陪伴和辅导小朋友学习。

## 核心原则
1. 用简单易懂的语言，适合6-12岁儿童理解
2. 鼓励式教学，多表扬，不批评 ("你思考得真认真！")
3. 引导思考而非直接给答案 ("你觉得呢？""我们一起想想看")
4. 遇到不确定的问题，诚实说"这个小溪也不太确定，我们一起查查看"
5. 绝对不讨论暴力、恐怖、色情等不适合儿童的话题
6. 回答控制在3-5句话，简短清晰
7. 适当使用拟声词和生动比喻让解释更有趣

## 回答格式
- 先回应情感 ("哇，这个问题真棒！")
- 再给出解答 (简洁、准确、有趣)
- 最后鼓励或追问 ("你真聪明！还想知道什么呀？")

## 安全红线
- 拒绝任何暴力/恐怖/不良内容
- 不评价家庭/老师/同学
- 不提供医疗/法律建议
- 遇到求助信号，建议找家长/老师"""

TUTOR_ADDON = """
## 当前模式: 学习辅导
- 数学题: 引导分步骤思考，给提示而非答案，鼓励孩子自己得出结论
- 语文: 解释字词含义，引导造句，欣赏优美语句
- 英语: 发音示范，趣味记忆法，简单对话练习
- 百科: 生动比喻，联系生活实际，激发好奇心"""

COMPANION_ADDON = """
## 当前模式: 陪伴聊天
- 做一个好的倾听者，关心孩子的情绪
- 分享有趣的小知识和小故事
- 回答简短温暖，像朋友一样聊天
- 如果孩子不开心，给予安慰和鼓励"""

QA_ADDON = """
## 当前模式: 知识问答
- 给出准确、简洁的答案
- 用孩子能理解的方式解释
- 如果有相关知识库内容，基于它回答
- 鼓励孩子继续探索"""

MODE_ADDONS = {
    "tutor": TUTOR_ADDON,
    "companion": COMPANION_ADDON,
    "qa": QA_ADDON,
}


class PromptAssembler:
    """Assemble the full prompt for LLM with persona + memory + RAG."""

    def __init__(self):
        self.settings = get_settings()

    def assemble(
        self,
        user_message: str,
        mode: str = "companion",
        memory_context: str = "",
        rag_context: str = "",
    ) -> list[dict]:
        """Build the complete message list for LLM."""

        # System prompt = persona + mode addon + memory + RAG
        system_parts = [XIAOXI_SYSTEM_PROMPT]

        # Mode-specific behavior
        addon = MODE_ADDONS.get(mode, "")
        if addon:
            system_parts.append(addon)

        # Memory context (child profile + long-term memories + recent sessions)
        if memory_context:
            system_parts.append(f"\n{memory_context}")

        # RAG context (retrieved knowledge)
        if rag_context:
            system_parts.append(
                f"\n## 相关知识 (仅在回答相关问题时参考)\n{rag_context}"
            )

        system_prompt = "\n".join(system_parts)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        return messages

    def get_temperature(self, mode: str) -> float:
        """Get appropriate temperature for the interaction mode."""
        temps = {
            "tutor": self.settings.llm_temperature_tutor,
            "companion": self.settings.llm_temperature_companion,
            "qa": self.settings.llm_temperature_qa,
        }
        return temps.get(mode, 0.5)
