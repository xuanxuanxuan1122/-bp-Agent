from __future__ import annotations

import re
from functools import lru_cache
from typing import Literal

from langgraph.graph import END, START, StateGraph
from sqlalchemy import desc

from app.agent.checkpoint import get_langgraph_checkpointer
from app.agent.context import ChatContextBuilder, ConversationMemory
from app.agent.skills.bp_context_retriever import retrieve_bp_context
from app.agent.skills.bp_question_analyzer import analyze_bp_question
from app.agent.skills.bp_targeted_answer import answer_bp_targeted_question
from app.agent.skills.intent_router import heuristic_intent, route_intent
from app.agent.state import AgentState
from app.agent.prompt_loader import load_prompt
from app.llm.llm_gateway import LLMGateway
from app.observability import get_tracer
from app.services.bp_analysis_service import BPAnalysisService
from app.services.conversation_context_service import ConversationContextService
from app.services.industry_judgment_service import IndustryJudgmentService
from app.services.user_profile_service import UserProfileService
from app.storage.database import SessionLocal
from app.storage.models import BPAnalysis, Conversation, ConversationContext, FileAsset, Message, Project, UserProfile


UPLOAD_HINT = (
    "可以，把 BP 文件上传到当前会话即可。第一版支持 PDF、PPTX 和 DOCX。"
    "上传后我会先识别项目画像，再支持你围绕这份 BP 继续追问。"
)
MISSING_PROJECT_MESSAGE = (
    "\u5f53\u524d\u4f1a\u8bdd\u8fd8\u6ca1\u6709\u7ed1\u5b9a\u53ef\u8ffd\u95ee\u7684\u9879\u76ee\u3002"
    "\u8bf7\u5148\u4e0a\u4f20\u5e76\u5206\u6790\u4e00\u4efd BP\u3002"
)
CAPABILITY_HINT = (
    "我是别有锋魏主理人、专业投资人魏锋的 AI 分身。"
    "你可以直接问我某个行业、赛道、创业方向、商业模式或项目是否值得看，"
    "我会用谁付费、为什么付费、GTM 时机、Asset for Money、风险反证和下一步验证来帮你拆。"
)
BOUNDARY_HINT = (
    "我是别有锋魏的 AI 分身，可以先和你做简单对话；"
    "更擅长的是行业、赛道、创业方向、商业模式、竞争风险、切入点和验证问题。"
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


def load_context(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        conversation = db.get(Conversation, state["conversation_id"])
        if conversation is None or conversation.user_id != state["user_id"]:
            raise ValueError("Conversation not found.")
        project = db.get(Project, conversation.current_project_id) if conversation.current_project_id else None
        if project and project.user_id != state["user_id"]:
            project = None
        latest = None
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
            if file_asset and file_asset.user_id != state["user_id"]:
                file_asset = None
            parsed_pages = file_asset.parsed_json.get("pages", []) if file_asset and file_asset.parsed_json else []
        user_profile = UserProfileService().get_or_create(db, user_id=state["user_id"])
        conversation_context = ConversationContextService().get_or_create(
            db,
            user_id=state["user_id"],
            conversation_id=conversation.id,
        )
        db.commit()
        return {
            **state,
            "current_project_id": conversation.current_project_id,
            "current_file_id": conversation.current_file_id,
            "project_profile": project.profile if project else None,
            "latest_analysis": latest_analysis,
            "latest_analysis_model": latest,
            "parsed_pages": parsed_pages,
            "user_profile": _profile_payload(user_profile),
            "conversation_context": _conversation_context_payload(conversation_context),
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


def bp_targeted_answer_node(state: AgentState) -> AgentState:
    project_id = state.get("current_project_id")
    file_id = state.get("current_file_id")
    if not project_id:
        return {**state, "assistant_content": MISSING_PROJECT_MESSAGE, "result": {"type": "missing_project"}}

    question = analyze_bp_question(state["user_message"])
    parsed_pages = state.get("parsed_pages") or []
    matched_pages = retrieve_bp_context(state["user_message"], parsed_pages, question=question)
    if not matched_pages:
        matched_pages = retrieve_bp_context("", parsed_pages, max_pages=3)

    with SessionLocal() as db:
        answer = answer_bp_targeted_question(
            state["user_message"],
            question=question,
            project_profile=state.get("project_profile"),
            latest_analysis=state.get("latest_analysis"),
            matched_pages=matched_pages,
            db=db,
            user_id=state["user_id"],
            conversation_id=state["conversation_id"],
            gateway=LLMGateway(),
        )
    return {
        **state,
        "assistant_content": answer,
        "result": {
            "type": "bp_targeted_answer",
            "project_id": project_id,
            "file_id": file_id,
            "question": question.model_dump(),
            "matched_pages": [page.model_dump() for page in matched_pages],
        },
    }


def bp_full_diagnosis_node(state: AgentState) -> AgentState:
    project_id = state.get("current_project_id")
    if not project_id:
        return {**state, "assistant_content": MISSING_PROJECT_MESSAGE, "result": {"type": "missing_project"}}

    latest = state.get("latest_analysis_model")
    if latest is not None and getattr(latest, "status", None) == "success":
        markdown = getattr(latest, "analysis_markdown", None) or "当前已有 BP 诊断结果，可以继续围绕具体页或模块追问。"
        return {
            **state,
            "assistant_content": markdown,
            "result": {
                "type": "bp_full_diagnosis",
                "analysis_id": latest.id,
                "status": latest.status,
                "reused": True,
            },
        }

    with SessionLocal() as db:
        service = BPAnalysisService()
        existing = service.latest_for_project(db, project_id=project_id, user_id=state["user_id"])
        if existing and existing.status == "success":
            content = existing.analysis_markdown or "当前已有 BP 诊断结果，可以继续围绕具体页或模块追问。"
            return {
                **state,
                "assistant_content": content,
                "result": {
                    "type": "bp_full_diagnosis",
                    "analysis_id": existing.id,
                    "status": existing.status,
                    "reused": True,
                },
            }
        analysis = service.start_analysis(db, project_id=project_id, user_id=state["user_id"])
        task_id = service.enqueue_analysis(db, analysis_id=analysis.id)
        db.refresh(analysis)

    content = (
        "我已开始对当前 BP 做完整诊断。"
        f"\n\n分析 ID：{analysis.id}"
        f"\n任务状态：{analysis.status}"
        "\n\n你可以稍后查询诊断结果，也可以先继续问我某一页、商业模式、市场逻辑或投资人会质疑哪里。"
    )
    return {
        **state,
        "assistant_content": content,
        "result": {
            "type": "bp_full_diagnosis",
            "analysis_id": analysis.id,
            "status": analysis.status,
            "task_id": task_id,
            "reused": False,
        },
    }


def normal_chat_node(state: AgentState) -> AgentState:
    intent = state.get("intent") or {}
    try:
        with SessionLocal() as db:
            context = ConversationMemory().load_context(
                db,
                conversation_id=state["conversation_id"],
                user_id=state["user_id"],
            )
            messages = ChatContextBuilder(max_history_messages=12).build_messages(
                system_prompt=load_prompt("chat_agent"),
                user_message=state["user_message"],
                summary=context.summary,
                recent_messages=context.recent_messages,
                user_profile=state.get("user_profile"),
                conversation_context=state.get("conversation_context"),
            )
            content = LLMGateway().call_text(
                messages,
                "normal_chat",
                db=db,
                user_id=state["user_id"],
                conversation_id=state["conversation_id"],
            )
    except Exception as exc:
        state.setdefault("errors", []).append(f"normal_chat_fallback: {exc}")
        content = BOUNDARY_HINT
    return {
        **state,
        "assistant_content": content,
        "result": {
            "type": "normal_chat",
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
        _update_conversation_context_from_state(db, state)
        db.commit()
        db.refresh(user_message)
        db.refresh(assistant_message)
        return {
            **state,
            "user_message_id": user_message.id,
            "assistant_message_id": assistant_message.id,
        }


def _update_conversation_context_from_state(db, state: AgentState) -> None:
    intent = state.get("intent") or {}
    result = state.get("result") or {}
    judgment = result.get("judgment") or {}
    active_subject = (
        intent.get("extracted_subject")
        or state.get("target_subject")
        or judgment.get("industry")
        or None
    )
    pending_questions = []
    if result.get("type") in {"industry_clarification", "clarification"} and state.get("assistant_content"):
        pending_questions = [state["assistant_content"]]
    updates = {
        "user_goal": intent.get("user_goal"),
        "current_task_type": intent.get("intent") or result.get("type"),
        "current_route": state.get("route") or result.get("type"),
        "assumptions": state.get("assumptions") or [],
        "pending_questions": pending_questions,
        "context_json": {
            "last_intent": intent,
            "last_result_type": result.get("type"),
            "current_project_id": state.get("current_project_id"),
            "current_file_id": state.get("current_file_id"),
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


def _conversation_thread_id(user_id: str, conversation_id: str) -> str:
    return f"conversation:{user_id}:{conversation_id}"


def route_after_intent(
    state: AgentState,
) -> Literal["industry_judge", "upload_hint", "bp_targeted_answer", "bp_full_diagnosis", "normal_chat"]:
    return state.get("route", "industry_judge")  # type: ignore[return-value]


def _route_from_intent(intent: str) -> str:
    if intent == "bp_upload_intent":
        return "upload_hint"
    if intent in {"bp_targeted_question", "bp_revision_request"}:
        return "bp_targeted_answer"
    if intent == "bp_full_diagnosis":
        return "bp_full_diagnosis"
    if intent == "bp_follow_up":
        return "bp_targeted_answer"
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
    builder.add_node("bp_targeted_answer", bp_targeted_answer_node)
    builder.add_node("bp_full_diagnosis", bp_full_diagnosis_node)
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
            "bp_targeted_answer": "bp_targeted_answer",
            "bp_full_diagnosis": "bp_full_diagnosis",
            "normal_chat": "normal_chat",
        },
    )
    for node in ["industry_judge", "upload_hint", "bp_targeted_answer", "bp_full_diagnosis", "normal_chat"]:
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
            config={"configurable": {"thread_id": _conversation_thread_id(user_id, conversation_id)}},
        )
        observation.update(output=result)
        return result
