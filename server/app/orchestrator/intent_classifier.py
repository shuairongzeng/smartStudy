"""Intent classifier: detect interaction mode from user message."""


class IntentClassifier:
    """Classify user intent to route to the right mode."""

    # Keywords that suggest tutoring mode
    TUTOR_KEYWORDS = [
        "作业", "题", "怎么算", "怎么做", "答案", "公式", "解题",
        "不会", "教我", "帮我", "这道", "几加几", "等于", "乘",
        "除", "分数", "方程", "面积", "周长", "单词", "课文",
        "拼音", "组词", "造句", "阅读", "写作", "英语", "数学",
        "语文", "科学",
    ]

    # Keywords that suggest Q&A mode
    QA_KEYWORDS = [
        "为什么", "是什么", "怎么回事", "什么意思", "告诉我",
        "知道吗", "有多", "多少", "几个", "哪里", "谁是",
        "什么时候", "历史", "地理", "科学", "宇宙", "星球",
        "动物", "植物",
    ]

    def classify(self, message: str) -> str:
        """
        Classify the intent of a user message.
        Returns: "tutor", "companion", or "qa"
        """
        msg = message.lower()

        # Check tutor keywords
        tutor_score = sum(1 for kw in self.TUTOR_KEYWORDS if kw in msg)
        qa_score = sum(1 for kw in self.QA_KEYWORDS if kw in msg)

        if tutor_score >= 2 or (tutor_score >= 1 and "题" in msg):
            return "tutor"
        elif qa_score >= 2 or msg.endswith("?") or msg.endswith("？"):
            return "qa"
        else:
            return "companion"
