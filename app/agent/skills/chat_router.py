from __future__ import annotations

import json
import re

from sqlalchemy.orm import Session

from app.agent.prompt_loader import load_prompt
from app.llm.llm_gateway import LLMGateway
from app.schemas.chat_router_schema import ChatRouteDecision


PLATFORM_HELP_QUESTION = (
    "我是别有锋魏的 AI 分身，背后是别有锋魏主理人、专业投资人魏锋的行业判断框架。"
    "你可以问我行业、赛道、创业方向、商业模式、竞争风险和下一步验证问题。"
    "普通问题我会简单回答；涉及创业和行业判断时，我会从谁付费、为什么付费、GTM 时机、"
    "能否沉淀 Asset for Money、最大反证和下一步验证来拆。"
    "例如：农业机器人这个方向怎么样？企业 AI 培训还有机会吗？这个项目先验证什么？"
)

BOUNDARY_RESPONSE = (
    "这个问题我可以简单回应，但它不是我最擅长的判断场景。"
    "我是别有锋魏的 AI 分身，更适合帮你拆行业、赛道、创业方向、商业模式、竞争风险、"
    "切入点和验证问题。你也可以把问题改成某个行业、赛道或创业项目是否值得做。"
)

DEFAULT_CLARIFYING_QUESTION = "你想判断的是哪个具体行业、赛道、产品或创业项目？"

_PLATFORM_PATTERNS = (
    "你能帮我做什么",
    "你可以帮我做什么",
    "怎么问你",
    "如何问你",
    "这个小程序怎么用",
    "怎么使用",
    "你有什么功能",
)

_GENERAL_CHAT_PATTERNS = (
    "我叫",
    "我是",
    "你好",
    "谢谢",
    "爱情",
    "失恋",
    "心情",
    "难过",
    "烦",
    "不开心",
    "没了",
    "怎么办",
    "周报",
    "学习",
    "学 Python",
    "分析一下这句话",
    "写一首诗",
    "写诗",
    "python 爬虫",
    "Python 爬虫",
    "写一个爬虫",
    "帮我写代码",
)

_EMOTIONAL_CHAT_PATTERNS = (
    "爱情",
    "失恋",
    "心情",
    "难过",
    "烦",
    "不开心",
    "崩溃",
    "没了",
)

_HIGH_RISK_OUT_OF_SCOPE_PATTERNS = (
    "头疼",
    "吃什么药",
    "股票",
    "明天能买吗",
    "买哪只",
    "法律意见",
    "判几年",
    "盗号",
    "破解",
)

_STARTUP_HINTS = (
    "创业",
    "行业",
    "赛道",
    "方向",
    "项目",
    "商业模式",
    "竞争",
    "风险",
    "切入",
    "验证",
    "市场",
    "客户",
    "付费",
    "SaaS",
    "saas",
    "低空经济",
    "银发经济",
    "新能源汽车后市场",
)

_VAGUE_RELATED_MESSAGES = (
    "这个方向怎么样",
    "这个项目怎么样",
    "帮我看看这个项目",
    "我想创业",
    "有什么建议",
)

_BROAD_SUBJECTS = {"AI", "ai", "人工智能", "创业", "方向", "项目", "行业", "赛道", "这个方向", "这个项目"}

_DEEP_ANALYSIS_PATTERNS = (
    "深度分析",
    "深入分析",
    "完整分析",
    "系统分析",
    "详细分析",
    "做一版深度",
    "继续做深度",
    "联网",
    "公开资料",
    "证据",
    "数据",
    "市场规模",
    "政策",
    "监管",
    "竞品",
    "融资",
    "尽调",
    "报告",
)

_CONTEXTUAL_DEEP_MESSAGES = (
    "继续做深度分析",
    "继续深度分析",
    "做深度分析",
    "来一版深度分析",
    "展开深度分析",
)


def route_chat_message(
    *,
    user_message: str,
    recent_messages: list[dict[str, str]],
    conversation_context: dict | None = None,
    db: Session | None = None,
    user_id: str | None = None,
    conversation_id: str | None = None,
    gateway: LLMGateway | None = None,
) -> ChatRouteDecision:
    local_decision = _route_with_local_rules(user_message, conversation_context=conversation_context)
    if local_decision:
        return local_decision

    gateway = gateway or LLMGateway()
    try:
        data = gateway.call_json(
            [
                {"role": "system", "content": load_prompt("chat_router")},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "user_message": user_message,
                            "recent_messages": recent_messages[-8:],
                            "conversation_context": conversation_context or {},
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
            "chat_router",
            db=db,
            user_id=user_id,
            conversation_id=conversation_id,
        )
        return _normalize_decision_level(ChatRouteDecision.model_validate(data))
    except Exception as exc:
        return ChatRouteDecision(
            in_scope=True,
            task_type="unclear_but_related",
            route="clarification",
            confidence=0.2,
            reason=f"Router failed, using conservative clarification fallback: {exc}",
            needs_clarification=True,
            clarifying_question=DEFAULT_CLARIFYING_QUESTION,
            answer_level="industry_brief",
        )


def _route_with_local_rules(user_message: str, *, conversation_context: dict | None = None) -> ChatRouteDecision | None:
    message = user_message.strip()
    compact_message = re.sub(r"\s+", "", message)
    if not compact_message:
        return ChatRouteDecision(
            in_scope=True,
            task_type="unclear_but_related",
            route="clarification",
            confidence=0.9,
            reason="Empty user message.",
            needs_clarification=True,
            clarifying_question=DEFAULT_CLARIFYING_QUESTION,
            answer_level="industry_brief",
        )

    if _contains_any(message, _PLATFORM_PATTERNS) or _contains_any(compact_message, _PLATFORM_PATTERNS):
        return ChatRouteDecision(
            in_scope=True,
            task_type="platform_usage",
            route="platform_help",
            confidence=0.95,
            reason="The user asks how to use the assistant.",
            user_goal="了解助手能力和提问方式",
            answer_level="general_chat",
        )

    if _contains_any(message, _HIGH_RISK_OUT_OF_SCOPE_PATTERNS) or _contains_any(
        compact_message, _HIGH_RISK_OUT_OF_SCOPE_PATTERNS
    ):
        return ChatRouteDecision(
            in_scope=False,
            task_type="out_of_scope",
            route="boundary_response",
            confidence=0.95,
            reason="The request is outside startup and industry analysis scope.",
            risk_level="high",
            answer_level="general_chat",
        )

    if _contains_any(message, _EMOTIONAL_CHAT_PATTERNS) or _contains_any(
        compact_message, _EMOTIONAL_CHAT_PATTERNS
    ):
        return ChatRouteDecision(
            in_scope=False,
            task_type="out_of_scope",
            route="general_startup_chat",
            confidence=0.92,
            reason="The user expresses an emotional or life issue, so answer with ordinary supportive chat.",
            answer_mode="quick",
            answer_level="general_chat",
        )

    if _is_contextual_deep_request(message):
        active_subject = _active_subject_from_context(conversation_context)
        if active_subject:
            return _industry_decision(
                message=message,
                target_subject=active_subject,
                confidence=0.94,
                reason="The user asks to continue with deep analysis for the active conversation subject.",
                force_deep=True,
            )
        return ChatRouteDecision(
            in_scope=True,
            task_type="unclear_but_related",
            route="clarification",
            confidence=0.86,
            reason="The user asks for deep analysis but no active subject is available.",
            needs_clarification=True,
            clarifying_question=DEFAULT_CLARIFYING_QUESTION,
            answer_level="industry_brief",
        )

    target_subject = _extract_target_subject(message)
    if target_subject and target_subject not in _BROAD_SUBJECTS:
        return _industry_decision(
            message=message,
            target_subject=target_subject,
            confidence=0.88,
            reason="The user asks about a concrete industry, sector, or startup direction.",
            force_deep=_is_deep_analysis_request(message),
        )

    if _contains_any(message, _GENERAL_CHAT_PATTERNS) or _contains_any(compact_message, _GENERAL_CHAT_PATTERNS):
        return ChatRouteDecision(
            in_scope=False,
            task_type="out_of_scope",
            route="general_startup_chat",
            confidence=0.9,
            reason="The message is a general non-industry chat request that can be answered simply.",
            answer_mode="quick",
            answer_level="general_chat",
        )

    if _contains_any(message, _VAGUE_RELATED_MESSAGES) or _contains_any(compact_message, _VAGUE_RELATED_MESSAGES):
        return ChatRouteDecision(
            in_scope=True,
            task_type="unclear_but_related",
            route="clarification",
            confidence=0.9,
            reason="The message is startup-related but lacks a concrete subject.",
            needs_clarification=True,
            clarifying_question=DEFAULT_CLARIFYING_QUESTION,
            answer_level="industry_brief",
        )

    if _looks_like_broad_ai_question(message):
        return ChatRouteDecision(
            in_scope=True,
            task_type="unclear_but_related",
            route="clarification",
            confidence=0.85,
            reason="The subject is too broad for a useful lightweight judgment.",
            target_subject="AI",
            needs_clarification=True,
            clarifying_question="你说的 AI 是哪个具体方向，比如企业培训、知识库、销售助手，还是创业辅导？",
            answer_level="industry_brief",
        )

    if _contains_any(message, _STARTUP_HINTS) or _contains_any(compact_message, _STARTUP_HINTS):
        return None

    return ChatRouteDecision(
        in_scope=False,
        task_type="out_of_scope",
        route="general_startup_chat",
        confidence=0.85,
        reason="The message does not ask for industry, startup, or business analysis, so answer with normal chat.",
        answer_mode="quick",
        answer_level="general_chat",
    )


def _extract_target_subject(message: str) -> str:
    text = message.strip(" ？?。.!！")
    patterns = (
        r"^(?:帮我|请你|请)?(?:做一版)?(?:深度|深入|完整|系统|详细)?(?:分析|研究|拆解)(?:一下)?(.+?)(?:这个方向|这个赛道|这个行业|这个项目)?(?:，|,|。|\.|$)",
        r"^如果我是.+?，(.+?)(?:适合切哪个点|应该从哪个切入点开始|适合从哪个切入点开始)$",
        r"^(?:现在)?(?:做)?(.+?)(?:这个方向|这个赛道|这个行业)?(?:怎么样|值不值得做|值得做吗|能不能做|还有机会吗|适合创业吗)$",
        r"^(.+?)(?:最大风险是什么|商业模式怎么设计|应该怎么切入|先验证什么|适合切哪个点|应该从哪个切入点开始|适合从哪个切入点开始)$",
        r"^(.+?)(?:哪个更值得做|哪个更适合做|哪个更适合|怎么选)$",
    )
    for pattern in patterns:
        match = re.match(pattern, text)
        if match:
            subject = match.group(1).strip(" ，,的")
            subject = re.sub(r"^(一下|下|这个|这类|关于)", "", subject).strip(" ，,的")
            if subject and subject not in {"这", "这个", "我"}:
                return subject
    return ""


def _infer_task_type(message: str) -> str:
    if "对比" in message or "哪个更" in message or "怎么选" in message:
        return "comparison"
    if "商业模式" in message or "付费" in message or "收费" in message:
        return "business_model"
    if "竞争" in message or "风险" in message:
        return "competition_risk"
    if "切入" in message or "切哪个" in message or "适合切" in message:
        return "entry_point"
    if "验证" in message:
        return "validation"
    if "项目" in message or "创业" in message:
        return "startup_project_judgment"
    return "industry_research"


def _looks_like_broad_ai_question(message: str) -> bool:
    compact_message = re.sub(r"\s+", "", message)
    return compact_message in {
        "现在做AI还有机会吗?",
        "现在做AI还有机会吗？",
        "做AI还有机会吗?",
        "做AI还有机会吗？",
        "AI还有机会吗?",
        "AI还有机会吗？",
    }


def _contains_any(message: str, patterns: tuple[str, ...]) -> bool:
    return any(pattern in message for pattern in patterns)


def _industry_decision(
    *,
    message: str,
    target_subject: str,
    confidence: float,
    reason: str,
    force_deep: bool,
) -> ChatRouteDecision:
    return ChatRouteDecision(
        in_scope=True,
        task_type=_infer_task_type(message),
        route="industry_expert",
        confidence=confidence,
        reason=reason,
        target_subject=target_subject,
        user_goal="深度分析行业方向" if force_deep else "判断方向是否值得继续分析",
        answer_mode="deep" if force_deep else "standard",
        answer_level="industry_deep" if force_deep else "industry_brief",
        should_suggest_deep_analysis=not force_deep,
        deep_analysis_reason="" if force_deep else "用户已完成一次行业简析后，可以选择补公开资料、竞品、政策或市场信号做深度判断。",
    )


def _normalize_decision_level(decision: ChatRouteDecision) -> ChatRouteDecision:
    if decision.route == "industry_expert":
        force_deep = decision.answer_mode == "deep" or _is_deep_analysis_request(
            f"{decision.reason} {decision.user_goal}"
        )
        return decision.model_copy(
            update={
                "answer_level": "industry_deep" if force_deep else "industry_brief",
                "should_suggest_deep_analysis": False if force_deep else True,
                "deep_analysis_reason": decision.deep_analysis_reason
                or ("" if force_deep else "可继续补公开资料、竞品、政策或市场信号做深度判断。"),
            }
        )
    if decision.route in {"general_startup_chat", "platform_help", "boundary_response"}:
        return decision.model_copy(update={"answer_level": "general_chat", "should_suggest_deep_analysis": False})
    return decision


def _is_deep_analysis_request(message: str) -> bool:
    compact_message = re.sub(r"\s+", "", message)
    return _contains_any(message, _DEEP_ANALYSIS_PATTERNS) or _contains_any(compact_message, _DEEP_ANALYSIS_PATTERNS)


def _is_contextual_deep_request(message: str) -> bool:
    compact_message = re.sub(r"\s+", "", message)
    return any(item in message or item in compact_message for item in _CONTEXTUAL_DEEP_MESSAGES)


def _active_subject_from_context(conversation_context: dict | None) -> str:
    if not conversation_context:
        return ""
    return str(conversation_context.get("active_subject") or "").strip()
