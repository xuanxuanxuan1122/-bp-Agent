from __future__ import annotations

from functools import lru_cache
from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.agent.checkpoint import get_langgraph_checkpointer
from app.agent.context import ChatContextBuilder, ConversationMemory
from app.agent.graphs.industry_expert_graph import run_industry_expert_graph
from app.agent.prompt_loader import load_prompt
from app.agent.skills.chat_router import BOUNDARY_RESPONSE, PLATFORM_HELP_QUESTION, route_chat_message
from app.agent.state import AgentState
from app.llm.llm_gateway import LLMGateway
from app.observability import get_tracer
from app.schemas.chat_router_schema import ChatRouteDecision
from app.services.conversation_context_service import ConversationContextService
from app.services.user_profile_service import UserProfileService
from app.storage.database import SessionLocal
from app.storage.models import Conversation, ConversationContext, Message, UserProfile


MAX_CHAT_HISTORY_MESSAGES = 20
CHAT_COMPACT_AFTER_MESSAGES = 40


def _profile_payload(profile: UserProfile) -> dict:
    return {
        "display_name": profile.display_name,
        "role": profile.role,
        "company_name": profile.company_name,
        "default_industry": profile.default_industry,
        "preferences": profile.preferences_json or {},
        "memory": profile.memory_json or {},
    }


def _conversation_context_payload(context: ConversationContext) -> dict:
    return {
        "active_subject": context.active_subject,
        "user_goal": context.user_goal,
        "current_task_type": context.current_task_type,
        "current_route": context.current_route,
        "confirmed_facts": context.confirmed_facts or [],
        "assumptions": context.assumptions or [],
        "pending_questions": context.pending_questions or [],
        "context": context.context_json or {},
    }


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
        user_profile = UserProfileService().get_or_create(db, user_id=state["user_id"])
        conversation_context = ConversationContextService().get_or_create(
            db,
            user_id=state["user_id"],
            conversation_id=conversation.id,
        )
        db.commit()
        return {
            **state,
            "chat_messages": context.recent_messages,
            "conversation_summary": context.summary,
            "user_profile": _profile_payload(user_profile),
            "conversation_context": _conversation_context_payload(conversation_context),
            "errors": state.get("errors", []),
        }


def call_chat_llm_node(state: AgentState) -> AgentState:
    messages = ChatContextBuilder(max_history_messages=MAX_CHAT_HISTORY_MESSAGES).build_messages(
        system_prompt=load_prompt("chat_agent"),
        user_message=state["user_message"],
        summary=state.get("conversation_summary"),
        recent_messages=state.get("chat_messages", []),
        user_profile=state.get("user_profile"),
        conversation_context=state.get("conversation_context"),
    )
    try:
        with SessionLocal() as db:
            content = LLMGateway().call_text(
                messages,
                "chat_agent",
                db=db,
                user_id=state["user_id"],
                conversation_id=state["conversation_id"],
            )
        fallback = False
        errors = state.get("errors", [])
    except Exception as exc:
        content = (
            "模型连接暂时不稳定，我先简单接住这个问题。\n\n"
            "如果你只是想聊聊，我在；如果你想继续问行业、赛道、项目或商业模式，"
            "可以直接把具体方向发给我。等连接恢复后，我会继续用更完整的判断方式回答。"
        )
        fallback = True
        errors = [*state.get("errors", []), f"chat_agent_llm_failed: {exc}"]
    return {
        **state,
        "assistant_content": content,
        "errors": errors,
        "result": {
            "type": "general_startup_chat",
            "route": state.get("router_decision"),
            "fallback": fallback,
        },
    }


def route_chat_node(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        decision = route_chat_message(
            user_message=state["user_message"],
            recent_messages=state.get("chat_messages", []),
            conversation_context=state.get("conversation_context"),
            db=db,
            user_id=state["user_id"],
            conversation_id=state["conversation_id"],
        )
    return {
        **state,
        "router_decision": decision.model_dump(),
        "answer_mode": decision.answer_mode,
        "answer_level": decision.answer_level,
        "boundary_reason": decision.reason if decision.route == "boundary_response" else None,
    }


def route_after_chat_router(
    state: AgentState,
) -> Literal["industry_expert", "clarification", "boundary_response", "platform_help", "general_startup_chat"]:
    return _decision_from_state_or_fallback(state).route


def boundary_response_node(state: AgentState) -> AgentState:
    decision = _decision_from_state_or_fallback(state)
    return {
        **state,
        "assistant_content": BOUNDARY_RESPONSE,
        "result": {
            "type": "boundary_response",
            "route": decision.model_dump(),
        },
    }


def clarification_response_node(state: AgentState) -> AgentState:
    decision = _decision_from_state_or_fallback(state)
    content = decision.clarifying_question or "你想判断的是哪个具体行业、赛道、产品或创业项目？"
    return {
        **state,
        "assistant_content": content,
        "result": {
            "type": "clarification",
            "route": decision.model_dump(),
        },
    }


def platform_help_node(state: AgentState) -> AgentState:
    decision = _decision_from_state_or_fallback(state)
    return {
        **state,
        "assistant_content": PLATFORM_HELP_QUESTION,
        "result": {
            "type": "platform_help",
            "route": decision.model_dump(),
        },
    }


def industry_expert_node(state: AgentState) -> AgentState:
    decision = _decision_from_state_or_fallback(state)
    subject = _resolve_industry_subject_for_chat_state(state, decision)
    try:
        expert_state = run_industry_expert_graph(
            user_id=state["user_id"],
            conversation_id=state["conversation_id"],
            user_message=state["user_message"],
            subject_hint=subject,
            answer_level=decision.answer_level,
            answer_mode=decision.answer_mode,
            force_deep_analysis=decision.answer_level == "industry_deep",
        )
    except Exception as exc:
        content = (
            f"模型连接暂时不稳定，我先保守接住「{subject}」这个问题。\n\n"
            "现在没法完成完整商业拆解，但可以先按三个问题自查："
            "谁是真正的付款人，为什么现在愿意付费，第一笔可收费交易怎么发生。\n\n"
            "等连接恢复后，我会继续从客户、交易、现金流和反证重新拆一遍。"
        )
        errors = [*state.get("errors", []), f"industry_expert_failed: {exc}"]
        return {
            **state,
            "assistant_content": content,
            "markdown": content,
            "errors": errors,
            "sub_agent_state": {
                "result": {"fallback": True, "error": str(exc)},
                "industry_understanding": {"target_subject": subject},
                "analysis_plan": None,
            },
            "result": {
                "type": "industry_expert",
                "route": decision.model_dump(),
                "fallback": True,
                "expert": {"fallback": True, "target_subject": subject},
            },
        }
    expert_result = expert_state.get("result") or {}
    content = _append_deep_analysis_cta_if_needed(
        expert_state.get("assistant_content") or "",
        decision,
    )
    markdown = _append_deep_analysis_cta_if_needed(
        expert_state.get("markdown") or content,
        decision,
    )
    return {
        **state,
        "assistant_content": content,
        "markdown": markdown,
        "industry_judgment_id": expert_state.get("industry_judgment_id"),
        "industry_judgment": expert_state.get("industry_judgment"),
        "qa_result": expert_state.get("qa_result"),
        "sub_agent_state": {
            "result": expert_result,
            "industry_understanding": expert_state.get("industry_understanding"),
            "analysis_plan": expert_state.get("analysis_plan"),
        },
        "result": {
            "type": "industry_expert",
            "route": decision.model_dump(),
            "judgment_id": expert_state.get("industry_judgment_id"),
            "judgment": expert_state.get("industry_judgment"),
            "expert": expert_result.get("expert"),
            "_qa": expert_state.get("qa_result"),
            "answer_level": decision.answer_level,
            "should_suggest_deep_analysis": decision.should_suggest_deep_analysis,
        },
    }


def _decision_from_state_or_fallback(state: AgentState) -> ChatRouteDecision:
    try:
        return ChatRouteDecision.model_validate(state.get("router_decision") or {})
    except Exception as exc:
        return ChatRouteDecision(
            in_scope=True,
            task_type="unclear_but_related",
            route="clarification",
            confidence=0.0,
            reason=f"Invalid router decision, using clarification fallback: {exc}",
            needs_clarification=True,
            clarifying_question="你想判断的是哪个具体行业、赛道、产品或创业项目？",
        )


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
                "agent": "chat_router",
                "route": state.get("router_decision"),
                "result": state.get("result"),
                "errors": state.get("errors", []),
            },
        )
        db.add(assistant_message)
        _update_conversation_context_from_chat_state(db, state)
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


def _resolve_industry_subject_for_chat_state(state: AgentState, decision: ChatRouteDecision) -> str:
    subject = (decision.target_subject or state.get("target_subject") or "").strip()
    context = state.get("conversation_context") or {}
    active_subject = (context.get("active_subject") or "").strip()
    if active_subject and (not subject or _is_contextual_subject(subject)):
        return active_subject
    state_subject = (state.get("target_subject") or "").strip()
    if subject and not _is_contextual_subject(subject):
        return subject
    return state_subject or active_subject or "这个方向"


def _is_contextual_subject(subject: str) -> bool:
    stripped = subject.strip()
    if stripped in {"这个方向", "这个项目", "这个机器", "这台机器", "我的机器"}:
        return True
    contextual_markers = ("这个", "这个机器", "这个方向", "这个项目", "这台", "那我", "我这个")
    return any(marker in stripped for marker in contextual_markers)


DEEP_ANALYSIS_CTA = (
    "\n\n---\n"
    "如果你准备认真推进，可以继续做一版深度分析。"
    "我会补公开资料、竞品/替代方案、政策或市场信号，再把结论落到首批客户、交易方式和验证路径上。"
    "你可以直接回复：继续做深度分析。"
)


def _append_deep_analysis_cta_if_needed(content: str, decision: ChatRouteDecision) -> str:
    if not content or not decision.should_suggest_deep_analysis:
        return content
    if decision.answer_level != "industry_brief":
        return content
    if "继续做深度分析" in content:
        return content
    return f"{content.rstrip()}{DEEP_ANALYSIS_CTA}"


def _update_conversation_context_from_chat_state(db, state: AgentState) -> None:
    decision = state.get("router_decision") or {}
    result = state.get("result") or {}
    sub_agent_state = state.get("sub_agent_state") or {}
    industry_understanding = sub_agent_state.get("industry_understanding") or state.get("industry_understanding") or {}
    active_subject = (
        industry_understanding.get("target_subject")
        or state.get("target_subject")
        or decision.get("target_subject")
        or None
    )
    if active_subject and _is_contextual_subject(str(active_subject)):
        previous_subject = (state.get("conversation_context") or {}).get("active_subject")
        active_subject = previous_subject or None
    pending_questions = []
    if decision.get("needs_clarification") and decision.get("clarifying_question"):
        pending_questions = [decision["clarifying_question"]]
    updates = {
        "user_goal": decision.get("user_goal"),
        "current_task_type": decision.get("task_type") or result.get("type"),
        "current_route": decision.get("route") or result.get("type"),
        "assumptions": industry_understanding.get("assumptions") or state.get("assumptions") or [],
        "pending_questions": pending_questions,
        "context_json": {
            "last_route_decision": decision,
            "last_result_type": result.get("type"),
            "latest_industry_understanding": industry_understanding,
        },
    }
    if active_subject:
        updates["active_subject"] = active_subject
    ConversationContextService().update(
        db,
        user_id=state["user_id"],
        conversation_id=state["conversation_id"],
        **updates,
    )


def _chat_thread_id(user_id: str, conversation_id: str) -> str:
    return f"chat:{user_id}:{conversation_id}"


@lru_cache
def build_chat_graph():
    builder = StateGraph(AgentState)
    builder.add_node("load_chat_history", load_chat_history_node)
    builder.add_node("chat_router", route_chat_node)
    builder.add_node("boundary_response", boundary_response_node)
    builder.add_node("clarification", clarification_response_node)
    builder.add_node("industry_expert", industry_expert_node)
    builder.add_node("platform_help", platform_help_node)
    builder.add_node("call_chat_llm", call_chat_llm_node)
    builder.add_node("save_chat_messages", save_chat_messages_node)

    builder.add_edge(START, "load_chat_history")
    builder.add_edge("load_chat_history", "chat_router")
    builder.add_conditional_edges(
        "chat_router",
        route_after_chat_router,
        {
            "industry_expert": "industry_expert",
            "clarification": "clarification",
            "boundary_response": "boundary_response",
            "platform_help": "platform_help",
            "general_startup_chat": "call_chat_llm",
        },
    )
    builder.add_edge("industry_expert", "save_chat_messages")
    builder.add_edge("clarification", "save_chat_messages")
    builder.add_edge("boundary_response", "save_chat_messages")
    builder.add_edge("platform_help", "save_chat_messages")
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
            config={"configurable": {"thread_id": _chat_thread_id(user_id, conversation_id)}},
        )
        observation.update(output=result)
        return result
