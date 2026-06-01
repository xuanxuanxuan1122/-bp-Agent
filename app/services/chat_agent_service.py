from sqlalchemy.orm import Session

from app.agent.context import ChatContextBuilder, ConversationMemory
from app.agent.graphs.chat_graph import run_chat_graph
from app.agent.prompt_loader import load_prompt
from app.agent.streaming import StreamEvent, StreamEventType
from app.llm.llm_gateway import LLMGateway
from app.schemas.conversation_schema import MessageCreate
from app.storage.database import SessionLocal
from app.storage.models import Conversation, Message


class ChatAgentService:
    def handle_message(
        self,
        db: Session,
        *,
        conversation_id: str,
        user_id: str,
        payload: MessageCreate,
    ) -> tuple[Conversation, Message, Message, dict | None]:
        conversation = db.get(Conversation, conversation_id)
        if conversation is None or conversation.user_id != user_id:
            raise ValueError("Conversation not found.")

        graph_state = run_chat_graph(
            user_id=user_id,
            conversation_id=conversation_id,
            user_message=payload.content,
        )
        conversation = db.get(Conversation, conversation_id)
        user_message = db.get(Message, graph_state.get("user_message_id"))
        assistant_message = db.get(Message, graph_state.get("assistant_message_id"))
        if conversation is None or user_message is None or assistant_message is None:
            raise ValueError("Chat graph did not save messages.")
        db.refresh(conversation)
        return conversation, user_message, assistant_message, graph_state.get("result")

    def stream_message(self, *, conversation_id: str, user_id: str, content: str):
        yield StreamEvent.create(
            StreamEventType.AGENT_START,
            data={"conversation_id": conversation_id},
        ).to_sse()

        try:
            with SessionLocal() as db:
                conversation = db.get(Conversation, conversation_id)
                if conversation is None or conversation.user_id != user_id:
                    raise ValueError("Conversation not found.")
                context = ConversationMemory().load_context(
                    db,
                    conversation_id=conversation_id,
                    user_id=user_id,
                )
                messages = ChatContextBuilder().build_messages(
                    system_prompt=load_prompt("chat_agent"),
                    user_message=content,
                    summary=context.summary,
                    recent_messages=context.recent_messages,
                )

            yield StreamEvent.create(
                StreamEventType.CONTEXT_LOADED,
                data={
                    "has_summary": bool(context.summary),
                    "recent_message_count": len(context.recent_messages),
                },
            ).to_sse()

            chunks: list[str] = []
            with SessionLocal() as db:
                for chunk in LLMGateway().stream_text(
                    messages,
                    "chat_agent",
                    db=db,
                    user_id=user_id,
                    conversation_id=conversation_id,
                ):
                    chunks.append(chunk)
                    yield StreamEvent.create(StreamEventType.LLM_CHUNK, data={"content": chunk}).to_sse()

            assistant_content = "".join(chunks)
            with SessionLocal() as db:
                user_message = Message(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    role="user",
                    content=content,
                    message_type="text",
                )
                db.add(user_message)
                db.flush()
                assistant_message = Message(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    role="assistant",
                    content=assistant_content,
                    message_type="text",
                    meta={"agent": "chat_agent", "stream": True, "result": {"type": "chat_agent_stream"}},
                )
                db.add(assistant_message)
                summary = ConversationMemory().maybe_compact(
                    db,
                    conversation_id=conversation_id,
                    user_id=user_id,
                )
                db.commit()
                yield StreamEvent.create(
                    StreamEventType.MESSAGE_SAVED,
                    data={
                        "user_message_id": user_message.id,
                        "assistant_message_id": assistant_message.id,
                        "conversation_summary_id": summary.id if summary else None,
                    },
                ).to_sse()

            yield StreamEvent.create(
                StreamEventType.AGENT_FINISH,
                data={"conversation_id": conversation_id},
            ).to_sse()
        except Exception as exc:
            yield StreamEvent.create(
                StreamEventType.ERROR,
                data={"message": str(exc)},
            ).to_sse()
