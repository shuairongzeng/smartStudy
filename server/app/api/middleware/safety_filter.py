"""Basic content safety filter."""

import re
from typing import Optional


class SafetyFilter:
    """Filter unsafe content for children's interactions."""

    # Words/patterns that should be blocked
    BLOCKED_PATTERNS = [
        r"自杀|自残|割腕",
        r"色情|裸体|性爱",
        r"毒品|吸毒",
        r"赌博",
        r"暴力|杀人|打架",
        r"恐怖|血腥",
    ]

    # Compiled patterns
    _compiled = [re.compile(p) for p in BLOCKED_PATTERNS]

    @classmethod
    def check_input(cls, text: str) -> tuple[bool, Optional[str]]:
        """
        Check if user input is safe.
        Returns (is_safe, reason).
        """
        for pattern in cls._compiled:
            if pattern.search(text):
                return False, f"输入包含不适合的内容"
        return True, None

    @classmethod
    def check_output(cls, text: str) -> tuple[bool, Optional[str]]:
        """
        Check if LLM output is safe for children.
        Returns (is_safe, reason).
        """
        for pattern in cls._compiled:
            if pattern.search(text):
                return False, f"回答包含不适合的内容"
        return True, None

    @classmethod
    def sanitize_output(cls, text: str) -> str:
        """Remove any unsafe content from output."""
        is_safe, _ = cls.check_output(text)
        if not is_safe:
            return "这个问题小溪不太方便回答呢，我们聊点别的好不好？"
        return text
