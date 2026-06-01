from __future__ import annotations

from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from app.agent.checkpoint import get_langgraph_checkpointer
from app.agent.context import ChatContextBuilder, ConversationMemory
from app.agent.prompt_loader import load_prompt
from app.agent.state import AgentState
from app.llm.llm_gateway import LLMGateway
from app.observability import get_tracer
from app.storage.database import SessionLocal
from app.storage.models import Conversation, Message


MAX_CHAT_HISTORY_MESSAGES = 20
CHAT_COMPACT_AFTER_MESSAGES = 40


def load_chat_history_node(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        conversation = db.get(Conversation, state["conversation_id"])
        if conversation is None or conversation.user_id != state["user_id"]:
            raise ValueError("Conversation not found.")
        context = ConversationMemory(recent_message_limit=MAX_CHAT_HISTORY_MESSAGES).load_context(
            db,
            conversation_id=conversation.id,
            user_id=state["user_id"],
        )
        return {
            **state,
            "chat_messages": context.recent_messages,
            "conversation_summary": context.summary,
            "errors": state.get("errors", []),
        }


def call_chat_llm_node(state: AgentState) -> AgentState:
    messages = ChatContextBuilder(max_history_messages=MAX_CHAT_HISTORY_MESSAGES).build_messages(
        system_prompt=load_prompt("chat_agent"),
        user_message=state["user_message"],
        summary=state.get("conversation_summary"),
        recent_messages=state.get("chat_messages", []),
    )
    with SessionLocal() as db:
        content = LLMGateway().call_text(
            messages,
            "chat_agent",
            db=db,
            user_id=state["user_id"],
            conversation_id=state["conversation_id"],
        )
    return {
        **state,
        "assistant_content": content,
        "result": {"type": "chat_agent"},
    }


def save_chat_messages_node(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        user_message = Message(
            conversation_id=state["conversation_id"],
            user_id=state["user_id"],
            role="user",
            content=state["user_message"],
            message_type="text",
        )
        db.add(user_message)
        db.flush()
        assistant_message = Message(
            conversation_id=state["conversation_id"],
            user_id=state["user_id"],
            role="assistant",
            content=state.get("assistant_content") or "",
            message_type="text",
            meta={
                "agent": "chat_agent",
                "result": state.get("result"),
                "errors": state.get("errors", []),
            },
        )
        db.add(assistant_message)
        summary = ConversationMemory(
            recent_message_limit=MAX_CHAT_HISTORY_MESSAGES,
            compact_after_messages=CHAT_COMPACT_AFTER_MESSAGES,
        ).maybe_compact(
            db,
            conversation_id=state["conversation_id"],
            user_id=state["user_id"],
        )
        db.commit()
        db.refresh(user_message)
        db.refresh(assistant_message)
        return {
            **state,
            "user_message_id": user_message.id,
            "assistant_message_id": assistant_message.id,
            "conversation_summary_id": summary.id if summary else None,
        }


@lru_cache
def build_chat_graph():
    builder = StateGraph(AgentState)
    builder.add_node("load_chat_history", load_chat_history_node)
    builder.add_node("call_chat_llm", call_chat_llm_node)
    builder.add_node("save_chat_messages", save_chat_messages_node)

    builder.add_edge(START, "load_chat_history")
    builder.add_edge("load_chat_history", "call_chat_llm")
    builder.add_edge("call_chat_llm", "save_chat_messages")
    builder.add_edge("save_chat_messages", END)
    return builder.compile(checkpointer=get_langgraph_checkpointer())


def run_chat_graph(*, user_id: str, conversation_id: str, user_message: str) -> AgentState:
    graph = build_chat_graph()
    initial_state: AgentState = {
        "user_id": user_id,
        "conversation_id": conversation_id,
        "user_message": user_message,
        "errors": [],
    }
    with get_tracer().graph(
        "chat_graph",
        input_data={"conversation_id": conversation_id, "user_message": user_message},
        metadata={"user_id": user_id},
    ) as observation:
        result = graph.invoke(
            initial_state,
            config={"configurable": {"thread_id": f"chat:{conversation_id}"}},
        )
        observation.update(output=result)
        return result
