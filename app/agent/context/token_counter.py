from __future__ import annotations


class TokenCounter:
    """Small local token estimator used for context budgeting.

    DeepSeek's exact tokenizer is not required for routing context. A conservative
    character-based estimate keeps this module dependency-free for the MVP.
    """

    def __init__(self, chars_per_token: int = 4) -> None:
        self.chars_per_token = max(chars_per_token, 1)
        self._cache: dict[str, int] = {}

    def count_text(self, text: str) -> int:
        if text in self._cache:
            return self._cache[text]
        count = max(1, len(text) // self.chars_per_token) if text else 0
        self._cache[text] = count
        return count

    def count_messages(self, messages: list[dict[str, str]]) -> int:
        return sum(self.count_text(message.get("content", "")) + 4 for message in messages)
