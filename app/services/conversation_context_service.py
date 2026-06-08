from typing import Any

from sqlalchemy.orm import Session

from app.storage.models import Conversation, ConversationContext


class ConversationContextService:
    def get_or_create(self, db: Session, *, user_id: str, conversation_id: str) -> ConversationContext:
        self._verify_conversation_owner(db, user_id=user_id, conversation_id=conversation_id)
        context = (
            db.query(ConversationContext)
            .filter(ConversationContext.user_id == user_id, ConversationContext.conversation_id == conversation_id)
            .first()
        )
        if context:
            self._normalize_json_fields(context)
            return context

        context = ConversationContext(
            user_id=user_id,
            conversation_id=conversation_id,
            confirmed_facts=[],
            assumptions=[],
            pending_questions=[],
            context_json={},
        )
        db.add(context)
        db.flush()
        return context

    def update(
        self,
        db: Session,
        *,
        user_id: str,
        conversation_id: str,
        **updates: Any,
    ) -> ConversationContext:
        context = self.get_or_create(db, user_id=user_id, conversation_id=conversation_id)
        allowed_fields = {
            "active_subject",
            "user_goal",
            "current_task_type",
            "current_route",
            "confirmed_facts",
            "assumptions",
            "pending_questions",
            "context_json",
        }
        for key, value in updates.items():
            if key in allowed_fields:
                setattr(context, key, self._safe_json_value(key, value))
        self._normalize_json_fields(context)
        db.flush()
        return context

    def reset(self, db: Session, *, user_id: str, conversation_id: str) -> ConversationContext:
        context = self.get_or_create(db, user_id=user_id, conversation_id=conversation_id)
        context.active_subject = None
        context.user_goal = None
        context.current_task_type = None
        context.current_route = None
        context.confirmed_facts = []
        context.assumptions = []
        context.pending_questions = []
        context.context_json = {}
        db.flush()
        return context

    @staticmethod
    def _verify_conversation_owner(db: Session, *, user_id: str, conversation_id: str) -> None:
        conversation = db.get(Conversation, conversation_id)
        if conversation is None or conversation.user_id != user_id:
            raise ValueError("Conversation not found.")

    @staticmethod
    def _safe_json_value(key: str, value: Any) -> Any:
        if key in {"confirmed_facts", "assumptions", "pending_questions"}:
            if value is None:
                return []
            if isinstance(value, list):
                return value
            return [value]
        if key == "context_json":
            return value if isinstance(value, dict) else {}
        return value

    @staticmethod
    def _normalize_json_fields(context: ConversationContext) -> None:
        context.confirmed_facts = context.confirmed_facts or []
        context.assumptions = context.assumptions or []
        context.pending_questions = context.pending_questions or []
        context.context_json = context.context_json or {}
