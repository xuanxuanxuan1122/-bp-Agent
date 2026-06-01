from __future__ import annotations

import re
from functools import lru_cache
from typing import Literal

from langgraph.graph import END, START, StateGraph
from sqlalchemy import desc

from app.agent.checkpoint import get_langgraph_checkpointer
from app.agent.skills.bp_follow_up import answer_bp_follow_up
from app.agent.skills.intent_router import heuristic_intent, route_intent
from app.agent.state import AgentState
from app.agent.tools import ProjectContextTools
from app.observability import get_tracer
from app.services.industry_judgment_service import IndustryJudgmentService
from app.storage.database import SessionLocal
from app.storage.models import BPAnalysis, Conversation, FileAsset, Message, Project


UPLOAD_HINT = (
    "\u53ef\u4ee5\uff0c\u628a BP \u6587\u4ef6\u4e0a\u4f20\u5230\u6587\u4ef6\u63a5\u53e3\u5373\u53ef\u3002"
    "\u7b2c\u4e00\u7248\u652f\u6301 PDF\u3001PPTX \u548c DOCX\u3002"
)
MISSING_PROJECT_MESSAGE = (
    "\u5f53\u524d\u4f1a\u8bdd\u8fd8\u6ca1\u6709\u7ed1\u5b9a\u53ef\u8ffd\u95ee\u7684\u9879\u76ee\u3002"
    "\u8bf7\u5148\u4e0a\u4f20\u5e76\u5206\u6790\u4e00\u4efd BP\u3002"
)
CAPABILITY_HINT = (
    "\u6211\u662f\u4e00\u4e2a\u8f7b\u91cf\u884c\u4e1a\u5206\u6790\u4e13\u5bb6\u3002"
    "\u4f60\u53ef\u4ee5\u76f4\u63a5\u95ee\u6211\u67d0\u4e2a\u884c\u4e1a\u3001\u8d5b\u9053\u6216\u521b\u4e1a\u65b9\u5411\u662f\u5426\u503c\u5f97\u770b\uff0c"
    "\u6211\u4f1a\u7ed9\u51fa\u673a\u4f1a\u3001\u98ce\u9669\u3001\u9002\u5408\u56e2\u961f\u548c\u4e0b\u4e00\u6b65\u9a8c\u8bc1\u5efa\u8bae\u3002"
)
BOUNDARY_HINT = (
    "\u8fd9\u4e2a\u95ee\u9898\u4e0d\u50cf\u662f\u884c\u4e1a\u5206\u6790\u6216\u8d5b\u9053\u5224\u65ad\u95ee\u9898\uff0c"
    "\u6211\u5c31\u4e0d\u542f\u52a8\u4e13\u5bb6\u5206\u6790\u6d41\u7a0b\u4e86\u3002\n\n"
    "\u4f60\u53ef\u4ee5\u8fd9\u6837\u95ee\u6211\uff1a\n"
    "1. AI \u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f\n"
    "2. \u94f6\u53d1\u7ecf\u6d4e\u91cc\u505a\u966a\u8bca\u670d\u52a1\u600e\u4e48\u6837\uff1f\n"
    "3. \u4f01\u4e1a AI \u57f9\u8bad\u8fd9\u4e2a\u8d5b\u9053\u8fd8\u6709\u673a\u4f1a\u5417\uff1f"
)
PUNCTUATION = " \uff0c,\u3002\uff1f?\uff01!"
SUBJECT_PREFIXES = [
    "\u6211\u60f3\u505a",
    "\u60f3\u505a",
    "\u56fd\u5185\u505a",
    "\u5982\u679c\u6211\u60f3\u505a",
    "\u505a\u4e00\u4e2a",
]
SUBJECT_SUFFIXES = [
    "\u8fd9\u4e2a\u65b9\u5411",
    "\u8fd9\u4e2a\u8d5b\u9053",
    "\u8fd9\u4e2a\u884c\u4e1a",
]
SUBJECT_PATTERNS = [
    r"^(?:\u6211\u60f3\u505a|\u60f3\u505a|\u56fd\u5185\u505a|\u5982\u679c\u6211\u60f3\u505a|\u505a\u4e00\u4e2a)?(.+?)(?:\u8fd9\u4e2a\u65b9\u5411|\u8fd9\u4e2a\u8d5b\u9053|\u8fd9\u4e2a\u884c\u4e1a)(?:\u503c\u5f97|\u600e\u4e48\u6837|\u5982\u4f55|\u80fd\u4e0d\u80fd|\u6709\u6ca1\u6709|\u662f\u5426|\u8fd8)",
    r"^(?:\u6211\u60f3\u505a|\u60f3\u505a|\u56fd\u5185\u505a|\u5982\u679c\u6211\u60f3\u505a|\u505a\u4e00\u4e2a)?(.+?)(?:\u503c\u5f97\u505a\u5417|\u503c\u5f97\u770b\u5417|\u600e\u4e48\u6837|\u5982\u4f55|\u8fd8\u6709\u673a\u4f1a\u5417|\u6709\u6ca1\u6709\u673a\u4f1a|\u80fd\u4e0d\u80fd\u505a|\u662f\u5426\u503c\u5f97)",
]


def load_context(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        conversation = db.get(Conversation, state["conversation_id"])
        if conversation is None or conversation.user_id != state["user_id"]:
            raise ValueError("Conversation not found.")
        project = db.get(Project, conversation.current_project_id) if conversation.current_project_id else None
        latest_analysis = None
        parsed_pages: list[dict] = []
        if project:
            latest = (
                db.query(BPAnalysis)
                .filter(BPAnalysis.project_id == project.id, BPAnalysis.user_id == state["user_id"])
                .order_by(desc(BPAnalysis.created_at))
                .first()
            )
            latest_analysis = latest.analysis_json if latest else None
            file_asset = db.get(FileAsset, project.source_file_id) if project.source_file_id else None
            parsed_pages = file_asset.parsed_json.get("pages", []) if file_asset and file_asset.parsed_json else []
        return {
            **state,
            "current_project_id": conversation.current_project_id,
            "current_file_id": conversation.current_file_id,
            "project_profile": project.profile if project else None,
            "latest_analysis": latest_analysis,
            "parsed_pages": parsed_pages,
            "errors": state.get("errors", []),
        }


def intent_router_node(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        try:
            decision = route_intent(
                state["user_message"],
                conversation_status=_conversation_status(db, state["conversation_id"]),
                has_uploaded_file=bool(state.get("current_file_id")),
                current_project_profile=state.get("project_profile"),
                db=db,
                user_id=state["user_id"],
                conversation_id=state["conversation_id"],
            )
        except Exception as exc:
            decision = heuristic_intent(state["user_message"], has_project=bool(state.get("current_project_id")))
            state.setdefault("errors", []).append(f"intent_router_fallback: {exc}")
        return {**state, "intent": decision.model_dump(), "route": _route_from_intent(decision.intent)}


def industry_judge_node(state: AgentState) -> AgentState:
    intent_subject = (state.get("intent") or {}).get("extracted_subject") or None
    subject_hint = _subject_hint_from_message(state["user_message"], intent_subject)
    with SessionLocal() as db:
        model, parsed, markdown = IndustryJudgmentService().create(
            db,
            subject=state["user_message"],
            user_id=state["user_id"],
            conversation_id=state["conversation_id"],
            subject_hint=subject_hint,
        )
        return {
            **state,
            "assistant_content": markdown,
            "markdown": markdown,
            "result": {
                "type": (model.judgment_json or {}).get("type", "industry_expert"),
                "judgment_id": model.id,
                "judgment": parsed.model_dump(),
                "expert": model.judgment_json,
            },
        }


def upload_hint_node(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        conversation = db.get(Conversation, state["conversation_id"])
        if conversation and conversation.user_id == state["user_id"]:
            conversation.status = "waiting_bp_upload"
            db.commit()
    return {**state, "assistant_content": UPLOAD_HINT, "result": {"type": "upload_instruction"}}


def bp_follow_up_node(state: AgentState) -> AgentState:
    project_id = state.get("current_project_id")
    file_id = state.get("current_file_id")
    if not project_id:
        return {**state, "assistant_content": MISSING_PROJECT_MESSAGE, "result": {"type": "missing_project"}}

    with SessionLocal() as db:
        tools = ProjectContextTools(db, user_id=state["user_id"])
        profile = tools.read_project_profile(project_id)
        latest_analysis = tools.read_latest_bp_analysis(project_id)
        parsed_pages = tools.read_parsed_bp(file_id) if file_id else []
        answer = answer_bp_follow_up(
            state["user_message"],
            project_profile=profile,
            latest_analysis=latest_analysis,
            parsed_pages=parsed_pages,
            db=db,
            user_id=state["user_id"],
            conversation_id=state["conversation_id"],
        )
    return {**state, "assistant_content": answer, "result": {"type": "bp_follow_up", "project_id": project_id}}


def normal_chat_node(state: AgentState) -> AgentState:
    intent = state.get("intent") or {}
    content = BOUNDARY_HINT if intent.get("is_industry_analysis") is False else CAPABILITY_HINT
    return {
        **state,
        "assistant_content": content,
        "result": {
            "type": "boundary_hint",
            "boundary_reason": intent.get("boundary_reason"),
            "intent": intent.get("intent"),
        },
    }


def save_messages_node(state: AgentState) -> AgentState:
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
            message_type="analysis" if state.get("result") else "text",
            meta={"intent": state.get("intent"), "result": state.get("result"), "errors": state.get("errors", [])},
        )
        db.add(assistant_message)
        db.commit()
        db.refresh(user_message)
        db.refresh(assistant_message)
        return {
            **state,
            "user_message_id": user_message.id,
            "assistant_message_id": assistant_message.id,
        }


def route_after_intent(state: AgentState) -> Literal["industry_judge", "upload_hint", "bp_follow_up", "normal_chat"]:
    return state.get("route", "industry_judge")  # type: ignore[return-value]


def _route_from_intent(intent: str) -> str:
    if intent == "bp_upload_intent":
        return "upload_hint"
    if intent == "bp_follow_up":
        return "bp_follow_up"
    if intent in {"industry_judgment", "project_idea_judgment"}:
        return "industry_judge"
    return "normal_chat"


def _subject_hint_from_message(user_message: str, intent_subject: str | None = None) -> str | None:
    normalized = user_message.strip().strip(PUNCTUATION)
    pattern_candidates: list[str] = []
    for pattern in SUBJECT_PATTERNS:
        match = re.search(pattern, normalized)
        if match:
            pattern_candidates.append(match.group(1).strip())
    cleaned_pattern_candidates = [
        _clean_subject_hint(candidate) for candidate in pattern_candidates if candidate and candidate.strip()
    ]
    cleaned_pattern_candidates = [candidate for candidate in cleaned_pattern_candidates if candidate]
    if cleaned_pattern_candidates:
        return max(cleaned_pattern_candidates, key=len)
    if intent_subject:
        return _clean_subject_hint(intent_subject)
    return None


def _clean_subject_hint(subject: str) -> str:
    cleaned = subject.strip(PUNCTUATION)
    for prefix in SUBJECT_PREFIXES:
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
    for suffix in SUBJECT_SUFFIXES:
        if cleaned.endswith(suffix):
            cleaned = cleaned[: -len(suffix)]
    trailing_phrases = [
        "\u503c\u5f97\u505a\u5417",
        "\u503c\u5f97\u770b\u5417",
        "\u600e\u4e48\u6837",
        "\u8fd8\u6709\u673a\u4f1a\u5417",
        "\u6709\u6ca1\u6709\u673a\u4f1a",
        "\u80fd\u4e0d\u80fd\u505a",
    ]
    for phrase in trailing_phrases:
        if cleaned.endswith(phrase):
            cleaned = cleaned[: -len(phrase)]
    return cleaned.strip(PUNCTUATION)


def _conversation_status(db, conversation_id: str) -> str:
    conversation = db.get(Conversation, conversation_id)
    return conversation.status if conversation else "idle"


@lru_cache
def build_conversation_graph():
    builder = StateGraph(AgentState)
    builder.add_node("load_context", load_context)
    builder.add_node("intent_router", intent_router_node)
    builder.add_node("industry_judge", industry_judge_node)
    builder.add_node("upload_hint", upload_hint_node)
    builder.add_node("bp_follow_up", bp_follow_up_node)
    builder.add_node("normal_chat", normal_chat_node)
    builder.add_node("save_messages", save_messages_node)

    builder.add_edge(START, "load_context")
    builder.add_edge("load_context", "intent_router")
    builder.add_conditional_edges(
        "intent_router",
        route_after_intent,
        {
            "industry_judge": "industry_judge",
            "upload_hint": "upload_hint",
            "bp_follow_up": "bp_follow_up",
            "normal_chat": "normal_chat",
        },
    )
    for node in ["industry_judge", "upload_hint", "bp_follow_up", "normal_chat"]:
        builder.add_edge(node, "save_messages")
    builder.add_edge("save_messages", END)
    return builder.compile(checkpointer=get_langgraph_checkpointer())


def run_conversation_graph(*, user_id: str, conversation_id: str, user_message: str) -> AgentState:
    graph = build_conversation_graph()
    initial_state: AgentState = {
        "user_id": user_id,
        "conversation_id": conversation_id,
        "user_message": user_message,
        "errors": [],
    }
    with get_tracer().graph(
        "conversation_graph",
        input_data={"conversation_id": conversation_id, "user_message": user_message},
        metadata={"user_id": user_id},
    ) as observation:
        result = graph.invoke(
            initial_state,
            config={"configurable": {"thread_id": conversation_id}},
        )
        observation.update(output=result)
        return result
