from __future__ import annotations

from sqlalchemy.orm import Session

from app.agent.prompt_loader import load_prompt
from app.llm.llm_gateway import LLMGateway
from app.schemas.intent_schema import IntentDecision


UPLOAD_WORDS = [
    "BP",
    "bp",
    "\u4e0a\u4f20",
    "\u5546\u4e1a\u8ba1\u5212\u4e66",
    "\u8ba1\u5212\u4e66",
    "\u770b\u6750\u6599",
]
BP_FOLLOW_WORDS = [
    "\u7b2c\u4e00\u9875",
    "\u9996\u9875",
    "\u8fd9\u4e00\u9875",
    "\u5546\u4e1a\u6a21\u5f0f",
    "\u6700\u5927\u95ee\u9898",
    "\u6295\u8d44\u4eba",
    "\u600e\u4e48\u6539",
    "\u91cd\u5199",
    "\u4fee\u6539",
    "\u878d\u8d44",
    "\u5e02\u573a\u89c4\u6a21",
    "\u5ba2\u6237",
    "\u75db\u70b9",
    "\u7ade\u4e89",
    "\u58c1\u5792",
    "\u8fd9\u4efd",
]
BP_FULL_ANALYSIS_WORDS = [
    "\u5b8c\u6574\u8bca\u65ad",
    "\u5b8c\u6574\u5206\u6790",
    "\u5168\u9762\u5206\u6790",
    "\u5206\u6790\u62a5\u544a",
    "\u6309\u6295\u8d44\u4eba\u89c6\u89d2\u5206\u6790",
    "\u6709\u54ea\u4e9b\u4e0d\u8db3",
]
BP_REVISION_WORDS = [
    "\u600e\u4e48\u6539",
    "\u91cd\u5199",
    "\u6539\u5199",
    "\u4f18\u5316\u8868\u8fbe",
    "\u8fd9\u4e00\u9875\u600e\u4e48\u5199",
    "\u7b2c\u4e00\u9875\u600e\u4e48\u5199",
]
INDUSTRY_ANALYSIS_WORDS = [
    "\u884c\u4e1a",
    "\u8d5b\u9053",
    "\u65b9\u5411",
    "\u5e02\u573a",
    "\u673a\u4f1a",
    "\u7ade\u4e89",
    "\u58c1\u5792",
    "\u5546\u4e1a\u5316",
    "\u4ed8\u8d39",
    "\u5ba2\u6237",
    "\u5207\u5165",
    "\u9a8c\u8bc1",
    "\u503c\u5f97\u505a",
    "\u503c\u5f97\u770b",
    "\u80fd\u4e0d\u80fd\u505a",
    "\u6709\u6ca1\u6709\u673a\u4f1a",
    "\u600e\u4e48\u6837",
]
NON_INDUSTRY_WORDS = [
    "\u6211\u53eb\u4ec0\u4e48",
    "\u6211\u662f\u8c01",
    "\u4f60\u662f\u8c01",
    "\u4f60\u53eb\u4ec0\u4e48",
    "\u4f60\u80fd\u505a\u4ec0\u4e48",
    "\u4f60\u597d",
    "\u8c22\u8c22",
]


def route_intent(
    user_message: str,
    *,
    conversation_status: str,
    has_uploaded_file: bool,
    current_project_profile: dict | None,
    db: Session,
    user_id: str,
    conversation_id: str | None = None,
    gateway: LLMGateway | None = None,
) -> IntentDecision:
    local_decision = classify_question_boundary(user_message, has_project=bool(current_project_profile))
    if local_decision.confidence >= 0.85:
        return local_decision

    gateway = gateway or LLMGateway()
    messages = [
        {"role": "system", "content": load_prompt("intent_router")},
        {
            "role": "user",
            "content": (
                "\u8bf7\u8bc6\u522b\u610f\u56fe\u5e76\u8f93\u51fa json\u3002\n\n"
                f"user_message: {user_message}\n"
                f"conversation_status: {conversation_status}\n"
                f"has_uploaded_file: {has_uploaded_file}\n"
                f"current_project_profile: {current_project_profile}"
            ),
        },
    ]
    data = gateway.call_json(
        messages,
        "intent_router",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    decision = IntentDecision.model_validate(data)
    return normalize_intent_decision(decision, user_message=user_message, has_project=bool(current_project_profile))


def heuristic_intent(user_message: str, *, has_project: bool = False) -> IntentDecision:
    return classify_question_boundary(user_message, has_project=has_project)


def classify_question_boundary(user_message: str, *, has_project: bool = False) -> IntentDecision:
    text = user_message.strip()
    if not text:
        return IntentDecision(
            intent="normal_chat",
            confidence=0.95,
            extracted_subject="",
            is_industry_analysis=False,
            boundary_reason="\u7a7a\u8f93\u5165",
            need_file=False,
            need_project_context=False,
            next_action="reply_boundary_hint",
        )
    if has_project and any(word in text for word in BP_FULL_ANALYSIS_WORDS):
        return IntentDecision(
            intent="bp_full_diagnosis",
            confidence=0.92,
            extracted_subject="\u5f53\u524d BP",
            is_industry_analysis=False,
            boundary_reason="\u7528\u6237\u8981\u6c42\u5bf9\u5df2\u7ed1\u5b9a BP \u8fdb\u884c\u5b8c\u6574\u8bca\u65ad",
            need_file=False,
            need_project_context=True,
            next_action="run_bp_full_diagnosis",
        )
    if has_project and any(word in text for word in BP_REVISION_WORDS):
        return IntentDecision(
            intent="bp_revision_request",
            confidence=0.9,
            extracted_subject="\u5f53\u524d BP",
            is_industry_analysis=False,
            boundary_reason="\u7528\u6237\u8981\u6c42\u56f4\u7ed5 BP \u505a\u4fee\u6539\u5efa\u8bae\u6216\u91cd\u5199",
            need_file=False,
            need_project_context=True,
            next_action="run_bp_targeted_answer",
        )
    if has_project and any(word in text for word in BP_FOLLOW_WORDS):
        return IntentDecision(
            intent="bp_targeted_question",
            confidence=0.9,
            extracted_subject="\u5f53\u524d\u9879\u76ee",
            is_industry_analysis=False,
            boundary_reason="\u7528\u6237\u5728\u8ffd\u95ee\u5df2\u7ed1\u5b9a\u7684 BP \u9879\u76ee",
            need_file=False,
            need_project_context=True,
            next_action="run_bp_targeted_answer",
        )
    if any(word in text for word in UPLOAD_WORDS):
        return IntentDecision(
            intent="bp_upload_intent",
            confidence=0.9,
            extracted_subject="BP",
            is_industry_analysis=False,
            boundary_reason="\u7528\u6237\u60f3\u4e0a\u4f20\u6216\u5206\u6790 BP",
            need_file=True,
            need_project_context=False,
            next_action="ask_upload_file",
        )
    if any(word in text for word in NON_INDUSTRY_WORDS):
        return IntentDecision(
            intent="normal_chat",
            confidence=0.9,
            extracted_subject=text,
            is_industry_analysis=False,
            boundary_reason="\u95ee\u9898\u5c5e\u4e8e\u95f2\u804a\u3001\u8eab\u4efd\u6216\u4ea7\u54c1\u80fd\u529b\u8bf4\u660e\uff0c\u4e0d\u9700\u8981\u884c\u4e1a\u4e13\u5bb6\u5206\u6790",
            need_file=False,
            need_project_context=False,
            next_action="reply_boundary_hint",
        )
    if any(word in text for word in INDUSTRY_ANALYSIS_WORDS):
        return IntentDecision(
            intent="industry_judgment",
            confidence=0.86,
            extracted_subject=text,
            is_industry_analysis=True,
            boundary_reason="\u95ee\u9898\u6d89\u53ca\u884c\u4e1a\u3001\u8d5b\u9053\u3001\u521b\u4e1a\u65b9\u5411\u6216\u5546\u4e1a\u9a8c\u8bc1",
            need_file=False,
            need_project_context=False,
            next_action="run_industry_expert",
        )
    return IntentDecision(
        intent="normal_chat",
        confidence=0.82,
        extracted_subject=text,
        is_industry_analysis=False,
        boundary_reason="\u672a\u8bc6\u522b\u5230\u884c\u4e1a\u5206\u6790\u3001\u8d5b\u9053\u5224\u65ad\u6216\u521b\u4e1a\u9a8c\u8bc1\u9700\u6c42",
        need_file=False,
        need_project_context=False,
        next_action="reply_boundary_hint",
    )


def normalize_intent_decision(decision: IntentDecision, *, user_message: str, has_project: bool) -> IntentDecision:
    if decision.intent in {"industry_judgment", "project_idea_judgment"}:
        return decision.model_copy(
            update={
                "is_industry_analysis": True,
                "boundary_reason": decision.boundary_reason
                or "\u6a21\u578b\u5224\u65ad\u8fd9\u662f\u884c\u4e1a\u6216\u521b\u4e1a\u65b9\u5411\u5206\u6790\u95ee\u9898",
                "next_action": decision.next_action or "run_industry_expert",
            }
        )
    if decision.intent == "normal_chat":
        local = classify_question_boundary(user_message, has_project=has_project)
        if local.is_industry_analysis:
            return local
        return decision.model_copy(
            update={
                "is_industry_analysis": False,
                "boundary_reason": decision.boundary_reason
                or "\u4e0d\u5c5e\u4e8e\u884c\u4e1a\u5206\u6790\u95ee\u9898",
                "next_action": decision.next_action or "reply_boundary_hint",
            }
        )
    return decision.model_copy(update={"is_industry_analysis": False})
