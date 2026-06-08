from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.storage.models import ConversationSummary, Message


@dataclass(frozen=True)
class ConversationContext:
    summary: str | None
    recent_messages: list[dict[str, str]]


class ConversationMemory:
    """Database-backed short history plus compact summary memory."""

    def __init__(self, *, recent_message_limit: int = 20, compact_after_messages: int = 40) -> None:
        self.recent_message_limit = recent_message_limit
        self.compact_after_messages = compact_after_messages

    def load_context(self, db: Session, *, conversation_id: str, user_id: str) -> ConversationContext:
        summary = (
            db.query(ConversationSummary)
            .filter(
                ConversationSummary.conversation_id == conversation_id,
                ConversationSummary.user_id == user_id,
            )
            .order_by(desc(ConversationSummary.updated_at))
            .first()
        )
        rows = (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id, Message.user_id == user_id)
            .order_by(desc(Message.created_at))
            .limit(self.recent_message_limit)
            .all()
        )
        recent_messages = [
            {"role": row.role, "content": row.content or ""}
            for row in reversed(rows)
            if row.role in {"user", "assistant", "system"} and row.content
        ]
        return ConversationContext(
            summary=summary.summary if summary else None,
            recent_messages=recent_messages,
        )

    def maybe_compact(self, db: Session, *, conversation_id: str, user_id: str) -> ConversationSummary | None:
        rows = (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id, Message.user_id == user_id)
            .order_by(Message.created_at.asc())
            .all()
        )
        if len(rows) <= self.compact_after_messages or len(rows) <= self.recent_message_limit:
            return None

        archived_rows = rows[: -self.recent_message_limit]
        latest_archived = archived_rows[-1]
        current = (
            db.query(ConversationSummary)
            .filter(
                ConversationSummary.conversation_id == conversation_id,
                ConversationSummary.user_id == user_id,
            )
            .order_by(desc(ConversationSummary.updated_at))
            .first()
        )
        if current and current.covered_message_id == latest_archived.id:
            return current

        summary_text = self._simple_summary(archived_rows)
        if current:
            current.summary = summary_text
            current.covered_message_id = latest_archived.id
            current.covered_message_count = len(archived_rows)
            current.meta = {"summary_type": "simple", "recent_message_limit": self.recent_message_limit}
            db.flush()
            return current

        summary = ConversationSummary(
            conversation_id=conversation_id,
            user_id=user_id,
            summary=summary_text,
            covered_message_id=latest_archived.id,
            covered_message_count=len(archived_rows),
            meta={"summary_type": "simple", "recent_message_limit": self.recent_message_limit},
        )
        db.add(summary)
        db.flush()
        return summary

    @staticmethod
    def _simple_summary(messages: list[Message]) -> str:
        user_count = sum(1 for message in messages if message.role == "user")
        assistant_count = sum(1 for message in messages if message.role == "assistant")
        recent_archived = [
            f"{message.role}: {(message.content or '').strip()[:120]}"
            for message in messages[-6:]
            if message.content
        ]
        lines = [
            "此前对话已归档为摘要。",
            f"已归档消息数：{len(messages)}",
            f"用户消息数：{user_count}",
            f"助手消息数：{assistant_count}",
        ]
        if recent_archived:
            lines.append("最近归档内容：")
            lines.extend(f"- {item}" for item in recent_archived)
        return "\n".join(lines)
