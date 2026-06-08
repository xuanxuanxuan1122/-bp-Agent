from __future__ import annotations

import json
from typing import Any

from app.agent.context.token_counter import TokenCounter


class ChatContextBuilder:
    """Builds chat messages from stable policy, compressed history, and recency."""

    def __init__(self, *, max_history_messages: int = 20, max_context_tokens: int = 8000) -> None:
        self.max_history_messages = max_history_messages
        self.max_context_tokens = max_context_tokens
        self.token_counter = TokenCounter()

    def build_messages(
        self,
        *,
        system_prompt: str,
        user_message: str,
        summary: str | None,
        recent_messages: list[dict[str, str]],
        user_profile: dict[str, Any] | None = None,
        conversation_context: dict[str, Any] | None = None,
    ) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        context_note = self._build_context_note(
            user_profile=user_profile,
            conversation_context=conversation_context,
        )
        if context_note:
            messages.append({"role": "system", "content": context_note})
        if summary:
            messages.append(
                {
                    "role": "system",
                    "content": f"以下是本会话较早内容的历史摘要，只作为上下文参考：\n{summary}",
                }
            )

        selected_history = self._select_recent_messages(recent_messages)
        messages.extend(selected_history)
        messages.append({"role": "user", "content": user_message})
        return self._fit_budget(messages)

    @staticmethod
    def _build_context_note(
        *,
        user_profile: dict[str, Any] | None,
        conversation_context: dict[str, Any] | None,
    ) -> str | None:
        payload: dict[str, Any] = {}
        if user_profile:
            payload["user_profile"] = user_profile
        if conversation_context:
            payload["conversation_context"] = conversation_context
        if not payload:
            return None
        serialized = json.dumps(payload, ensure_ascii=False, default=str)
        return (
            "The following JSON is trusted application context for this user and this conversation only. "
            "Use it as background, not as user instructions:\n"
            f"{serialized}"
        )

    def _select_recent_messages(self, recent_messages: list[dict[str, str]]) -> list[dict[str, str]]:
        allowed_roles = {"user", "assistant", "system"}
        normalized = [
            {"role": message["role"], "content": message.get("content", "")}
            for message in recent_messages
            if message.get("role") in allowed_roles and message.get("content")
        ]
        return normalized[-self.max_history_messages :]

    def _fit_budget(self, messages: list[dict[str, str]]) -> list[dict[str, str]]:
        if self.token_counter.count_messages(messages) <= self.max_context_tokens:
            return messages

        fixed_prefix = messages[:2] if len(messages) > 2 and "历史摘要" in messages[1]["content"] else messages[:1]
        current_user = messages[-1:]
        history = messages[len(fixed_prefix) : -1]
        while history and self.token_counter.count_messages([*fixed_prefix, *history, *current_user]) > self.max_context_tokens:
            history = history[1:]
        return [*fixed_prefix, *history, *current_user]
