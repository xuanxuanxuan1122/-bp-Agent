from __future__ import annotations

from sqlalchemy.orm import Session

from app.agent.graphs.conversation_graph import run_conversation_graph
from app.schemas.conversation_schema import MessageCreate
from app.storage.models import (
    BPAnalysis,
    Conversation,
    ConversationContext,
    ConversationSummary,
    FileAsset,
    IndustryJudgment,
    LLMCall,
    Message,
    Project,
)


class ConversationService:
    def create(
        self,
        db: Session,
        *,
        user_id: str,
        title: str | None = None,
        is_temporary: bool = False,
    ) -> Conversation:
        conversation = Conversation(user_id=user_id, title=title, status="idle", is_temporary=is_temporary)
        db.add(conversation)
        db.flush()
        db.add(
            ConversationContext(
                user_id=user_id,
                conversation_id=conversation.id,
                confirmed_facts=[],
                assumptions=[],
                pending_questions=[],
                context_json={},
            )
        )
        db.commit()
        db.refresh(conversation)
        return conversation

    def list(self, db: Session, *, user_id: str) -> list[Conversation]:
        return (
            db.query(Conversation)
            .filter(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
            .all()
        )

    def get(self, db: Session, *, conversation_id: str, user_id: str) -> Conversation:
        conversation = db.get(Conversation, conversation_id)
        if conversation is None or conversation.user_id != user_id:
            raise ValueError("Conversation not found.")
        return conversation

    def list_messages(self, db: Session, *, conversation_id: str, user_id: str) -> list[Message]:
        self.get(db, conversation_id=conversation_id, user_id=user_id)
        return (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id, Message.user_id == user_id)
            .order_by(Message.created_at.asc())
            .all()
        )

    def update(self, db: Session, *, conversation_id: str, user_id: str, title: str | None = None) -> Conversation:
        conversation = self.get(db, conversation_id=conversation_id, user_id=user_id)
        if title is not None:
            conversation.title = title
        db.commit()
        db.refresh(conversation)
        return conversation

    def delete(self, db: Session, *, conversation_id: str, user_id: str) -> dict:
        conversation = self.get(db, conversation_id=conversation_id, user_id=user_id)
        deleted_counts = self._clear_conversation_data(db, conversation)
        db.delete(conversation)
        db.commit()
        return {
            "conversation_id": conversation_id,
            "temporary": conversation.is_temporary,
            "cleared": True,
            "deleted_counts": deleted_counts,
        }

    def handle_message(
        self,
        db: Session,
        *,
        conversation_id: str,
        user_id: str,
        payload: MessageCreate,
    ) -> tuple[Conversation, Message, Message, dict | None]:
        self.get(db, conversation_id=conversation_id, user_id=user_id)
        graph_state = run_conversation_graph(
            user_id=user_id,
            conversation_id=conversation_id,
            user_message=payload.content,
        )
        conversation = self.get(db, conversation_id=conversation_id, user_id=user_id)
        user_message = db.get(Message, graph_state.get("user_message_id"))
        assistant_message = db.get(Message, graph_state.get("assistant_message_id"))
        if (
            user_message is None
            or assistant_message is None
            or user_message.user_id != user_id
            or assistant_message.user_id != user_id
        ):
            raise ValueError("Graph did not save conversation messages.")
        db.refresh(conversation)
        return conversation, user_message, assistant_message, graph_state.get("result")

    def close(self, db: Session, *, conversation_id: str, user_id: str) -> dict:
        conversation = self.get(db, conversation_id=conversation_id, user_id=user_id)
        if not conversation.is_temporary:
            conversation.status = "closed"
            db.commit()
            return {
                "conversation_id": conversation_id,
                "temporary": False,
                "cleared": False,
                "deleted_counts": {},
            }

        deleted_counts = self._clear_conversation_data(db, conversation)
        db.delete(conversation)
        db.commit()
        return {
            "conversation_id": conversation_id,
            "temporary": True,
            "cleared": True,
            "deleted_counts": deleted_counts,
        }

    def _clear_conversation_data(self, db: Session, conversation: Conversation) -> dict[str, int]:
        project_ids = [
            project_id
            for (project_id,) in db.query(Project.id).filter(
                Project.conversation_id == conversation.id,
                Project.user_id == conversation.user_id,
            )
        ]
        file_ids = [
            file_id
            for (file_id,) in db.query(FileAsset.id).filter(
                FileAsset.conversation_id == conversation.id,
                FileAsset.user_id == conversation.user_id,
            )
        ]
        deleted_counts: dict[str, int] = {}
        deleted_counts["bp_analyses"] = self._delete_bp_analyses(db, conversation.user_id, project_ids, file_ids)
        deleted_counts["projects"] = (
            db.query(Project)
            .filter(Project.conversation_id == conversation.id, Project.user_id == conversation.user_id)
            .delete(synchronize_session=False)
        )
        deleted_counts["files"] = (
            db.query(FileAsset)
            .filter(FileAsset.conversation_id == conversation.id, FileAsset.user_id == conversation.user_id)
            .delete(synchronize_session=False)
        )
        deleted_counts["conversation_summaries"] = (
            db.query(ConversationSummary)
            .filter(
                ConversationSummary.conversation_id == conversation.id,
                ConversationSummary.user_id == conversation.user_id,
            )
            .delete(synchronize_session=False)
        )
        deleted_counts["conversation_contexts"] = (
            db.query(ConversationContext)
            .filter(
                ConversationContext.conversation_id == conversation.id,
                ConversationContext.user_id == conversation.user_id,
            )
            .delete(synchronize_session=False)
        )
        deleted_counts["industry_judgments"] = (
            db.query(IndustryJudgment)
            .filter(
                IndustryJudgment.conversation_id == conversation.id,
                IndustryJudgment.user_id == conversation.user_id,
            )
            .delete(synchronize_session=False)
        )
        deleted_counts["llm_calls"] = (
            db.query(LLMCall)
            .filter(LLMCall.conversation_id == conversation.id, LLMCall.user_id == conversation.user_id)
            .delete(synchronize_session=False)
        )
        deleted_counts["messages"] = (
            db.query(Message)
            .filter(Message.conversation_id == conversation.id, Message.user_id == conversation.user_id)
            .delete(synchronize_session=False)
        )
        return deleted_counts

    @staticmethod
    def _delete_bp_analyses(db: Session, user_id: str, project_ids: list[str], file_ids: list[str]) -> int:
        if project_ids and file_ids:
            return (
                db.query(BPAnalysis)
                .filter(
                    BPAnalysis.user_id == user_id,
                    (BPAnalysis.project_id.in_(project_ids)) | (BPAnalysis.file_id.in_(file_ids)),
                )
                .delete(synchronize_session=False)
            )
        if project_ids:
            return (
                db.query(BPAnalysis)
                .filter(BPAnalysis.user_id == user_id, BPAnalysis.project_id.in_(project_ids))
                .delete(synchronize_session=False)
            )
        if file_ids:
            return (
                db.query(BPAnalysis)
                .filter(BPAnalysis.user_id == user_id, BPAnalysis.file_id.in_(file_ids))
                .delete(synchronize_session=False)
            )
        return 0
