from __future__ import annotations

import json
from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.agent.prompt_loader import load_prompt
from app.llm.llm_gateway import LLMGateway
from app.schemas.industry_expert_schema import (
    BusinessModelAnalysis,
    CustomerDemandAnalysis,
    IndustryAnalysisPlan,
    IndustryAnswerStrategy,
    IndustryExpertAnswer,
    IndustryExpertQA,
    IndustryOpportunityAnalysis,
    IndustryQuestionUnderstanding,
    IndustryRiskAnalysis,
    InvestorSynthesis,
    RiskDisconfirmationAnalysis,
)


def understand_industry_question(
    *,
    user_message: str,
    recent_messages: list[dict[str, str]],
    db: Session,
    user_id: str,
    conversation_id: str | None,
    gateway: LLMGateway | None = None,
) -> IndustryQuestionUnderstanding:
    gateway = gateway or LLMGateway()
    data = gateway.call_json(
        [
            {"role": "system", "content": load_prompt("industry_question_analyzer")},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_message": user_message,
                        "recent_messages": recent_messages[-8:],
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "industry_question_analyzer",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return IndustryQuestionUnderstanding.model_validate(data)


def plan_answer_strategy(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    gateway: LLMGateway | None = None,
) -> IndustryAnswerStrategy:
    gateway = gateway or LLMGateway()
    data = gateway.call_json(
        [
            {"role": "system", "content": load_prompt("industry_answer_strategy")},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_message": user_message,
                        "understanding": understanding.model_dump(),
                        "analysis_plan": plan.model_dump(),
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "industry_answer_strategy",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return IndustryAnswerStrategy.model_validate(data)


def analyze_customer_demand(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    method_cards: list[dict],
    fallback_analysis: CustomerDemandAnalysis,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    gateway: LLMGateway | None = None,
) -> CustomerDemandAnalysis:
    gateway = gateway or LLMGateway()
    data = gateway.call_json(
        [
            {"role": "system", "content": load_prompt("industry_customer_agent")},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_message": user_message,
                        "understanding": understanding.model_dump(),
                        "method_cards": method_cards,
                        "fallback_analysis": fallback_analysis.model_dump(),
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "industry_customer_agent",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return CustomerDemandAnalysis.model_validate(data)


def analyze_business_model(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    customer_analysis: CustomerDemandAnalysis,
    method_cards: list[dict],
    fallback_analysis: BusinessModelAnalysis,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    gateway: LLMGateway | None = None,
) -> BusinessModelAnalysis:
    gateway = gateway or LLMGateway()
    data = gateway.call_json(
        [
            {"role": "system", "content": load_prompt("industry_business_model_agent")},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_message": user_message,
                        "understanding": understanding.model_dump(),
                        "customer_analysis": customer_analysis.model_dump(),
                        "method_cards": method_cards,
                        "fallback_analysis": fallback_analysis.model_dump(),
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "industry_business_model_agent",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return BusinessModelAnalysis.model_validate(data)


def analyze_risk_disconfirmation(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    customer_analysis: CustomerDemandAnalysis,
    business_model_analysis: BusinessModelAnalysis,
    method_cards: list[dict],
    fallback_analysis: RiskDisconfirmationAnalysis,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    gateway: LLMGateway | None = None,
) -> RiskDisconfirmationAnalysis:
    gateway = gateway or LLMGateway()
    data = gateway.call_json(
        [
            {"role": "system", "content": load_prompt("industry_risk_agent")},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_message": user_message,
                        "understanding": understanding.model_dump(),
                        "customer_analysis": customer_analysis.model_dump(),
                        "business_model_analysis": business_model_analysis.model_dump(),
                        "method_cards": method_cards,
                        "fallback_analysis": fallback_analysis.model_dump(),
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "industry_risk_agent",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return RiskDisconfirmationAnalysis.model_validate(data)


def synthesize_investor_judgment(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    customer_analysis: CustomerDemandAnalysis,
    business_model_analysis: BusinessModelAnalysis,
    risk_disconfirmation_analysis: RiskDisconfirmationAnalysis,
    fallback_synthesis: InvestorSynthesis,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    gateway: LLMGateway | None = None,
) -> InvestorSynthesis:
    gateway = gateway or LLMGateway()
    data = gateway.call_json(
        [
            {"role": "system", "content": load_prompt("industry_investor_synthesis")},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_message": user_message,
                        "understanding": understanding.model_dump(),
                        "customer_analysis": customer_analysis.model_dump(),
                        "business_model_analysis": business_model_analysis.model_dump(),
                        "risk_disconfirmation_analysis": risk_disconfirmation_analysis.model_dump(),
                        "fallback_synthesis": fallback_synthesis.model_dump(),
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "industry_investor_synthesis",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return InvestorSynthesis.model_validate(data)


def write_industry_answer(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
    opportunity_analysis: IndustryOpportunityAnalysis,
    risk_analysis: IndustryRiskAnalysis,
    decision_mode: dict | None = None,
    customer_analysis: dict | None = None,
    business_model_analysis: dict | None = None,
    risk_disconfirmation_analysis: dict | None = None,
    investor_synthesis: dict | None = None,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    rewrite_instruction: str | None = None,
    gateway: LLMGateway | None = None,
) -> IndustryExpertAnswer:
    gateway = gateway or LLMGateway()
    data = gateway.call_json(
        [
            {"role": "system", "content": load_prompt("industry_answer_writer")},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_message": user_message,
                        "understanding": understanding.model_dump(),
                        "analysis_plan": plan.model_dump(),
                        "decision_mode": decision_mode or {},
                        "customer_analysis": customer_analysis or {},
                        "business_model_analysis": business_model_analysis or {},
                        "risk_disconfirmation_analysis": risk_disconfirmation_analysis or {},
                        "investor_synthesis": investor_synthesis or {},
                        "opportunity_analysis": opportunity_analysis.model_dump(),
                        "risk_analysis": risk_analysis.model_dump(),
                        "writer_rule": (
                            "不得改变 investor_synthesis 中的 judgment_level、fatal_risk、"
                            "bet_condition、stop_condition、next_action，只能把它们转成结构化回答。"
                        ),
                        "hard_requirement": (
                            f"最终回答必须围绕“{understanding.target_subject}”这个具体对象，"
                            "不要泛化成更大的行业。industry 字段必须等于 understanding.target_subject。"
                        ),
                        "rewrite_instruction": rewrite_instruction or "",
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "industry_answer_writer",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return IndustryExpertAnswer.model_validate(data)


def write_dynamic_industry_answer(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
    answer_strategy: IndustryAnswerStrategy,
    opportunity_analysis: IndustryOpportunityAnalysis,
    risk_analysis: IndustryRiskAnalysis,
    structured_answer: IndustryExpertAnswer,
    evidence_summary: dict | None = None,
    method_cards: list[dict] | None = None,
    decision_mode: dict | None = None,
    customer_analysis: dict | None = None,
    business_model_analysis: dict | None = None,
    risk_disconfirmation_analysis: dict | None = None,
    investor_synthesis: dict | None = None,
    recent_messages: list[dict[str, str]] | None = None,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    rewrite_instruction: str | None = None,
    gateway: LLMGateway | None = None,
) -> str:
    gateway = gateway or LLMGateway()
    return gateway.call_text(
        build_dynamic_industry_answer_messages(
            user_message=user_message,
            understanding=understanding,
            plan=plan,
            answer_strategy=answer_strategy,
            opportunity_analysis=opportunity_analysis,
            risk_analysis=risk_analysis,
            structured_answer=structured_answer,
            evidence_summary=evidence_summary,
            method_cards=method_cards,
            decision_mode=decision_mode,
            customer_analysis=customer_analysis,
            business_model_analysis=business_model_analysis,
            risk_disconfirmation_analysis=risk_disconfirmation_analysis,
            investor_synthesis=investor_synthesis,
            recent_messages=recent_messages,
            rewrite_instruction=rewrite_instruction,
        ),
        "industry_dynamic_answer_writer",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )


def stream_dynamic_industry_answer(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
    answer_strategy: IndustryAnswerStrategy,
    opportunity_analysis: IndustryOpportunityAnalysis,
    risk_analysis: IndustryRiskAnalysis,
    structured_answer: IndustryExpertAnswer,
    evidence_summary: dict | None = None,
    method_cards: list[dict] | None = None,
    decision_mode: dict | None = None,
    customer_analysis: dict | None = None,
    business_model_analysis: dict | None = None,
    risk_disconfirmation_analysis: dict | None = None,
    investor_synthesis: dict | None = None,
    recent_messages: list[dict[str, str]] | None = None,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    rewrite_instruction: str | None = None,
    gateway: LLMGateway | None = None,
) -> Iterator[str]:
    gateway = gateway or LLMGateway()
    yield from gateway.stream_text(
        build_dynamic_industry_answer_messages(
            user_message=user_message,
            understanding=understanding,
            plan=plan,
            answer_strategy=answer_strategy,
            opportunity_analysis=opportunity_analysis,
            risk_analysis=risk_analysis,
            structured_answer=structured_answer,
            evidence_summary=evidence_summary,
            method_cards=method_cards,
            decision_mode=decision_mode,
            customer_analysis=customer_analysis,
            business_model_analysis=business_model_analysis,
            risk_disconfirmation_analysis=risk_disconfirmation_analysis,
            investor_synthesis=investor_synthesis,
            recent_messages=recent_messages,
            rewrite_instruction=rewrite_instruction,
        ),
        "industry_dynamic_answer_writer",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )


def build_dynamic_industry_answer_messages(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
    answer_strategy: IndustryAnswerStrategy,
    opportunity_analysis: IndustryOpportunityAnalysis,
    risk_analysis: IndustryRiskAnalysis,
    structured_answer: IndustryExpertAnswer,
    evidence_summary: dict | None = None,
    method_cards: list[dict] | None = None,
    decision_mode: dict | None = None,
    customer_analysis: dict | None = None,
    business_model_analysis: dict | None = None,
    risk_disconfirmation_analysis: dict | None = None,
    investor_synthesis: dict | None = None,
    recent_messages: list[dict[str, str]] | None = None,
    rewrite_instruction: str | None = None,
) -> list[dict[str, str]]:
    recent_context = (recent_messages or [])[-8:]
    return [
        {"role": "system", "content": load_prompt("industry_dynamic_answer_writer")},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "user_message": user_message,
                    "understanding": understanding.model_dump(),
                    "analysis_plan": plan.model_dump(),
                    "answer_strategy": answer_strategy.model_dump(),
                    "opportunity_analysis": opportunity_analysis.model_dump(),
                    "risk_analysis": risk_analysis.model_dump(),
                    "structured_answer": structured_answer.model_dump(),
                    "evidence_summary": evidence_summary or {"used": False},
                    "method_cards": method_cards or [],
                    "decision_mode": decision_mode or {},
                    "customer_analysis": customer_analysis or {},
                    "business_model_analysis": business_model_analysis or {},
                    "risk_disconfirmation_analysis": risk_disconfirmation_analysis or {},
                    "investor_synthesis": investor_synthesis or {},
                    "recent_messages": recent_context,
                    "hard_requirement": (
                        f"最终回答必须围绕“{understanding.target_subject}”这个具体对象。"
                        "不要泛化成 AI 行业、银发经济、低空经济等更大的行业；"
                        "如果要提大行业，只能作为背景，不能替代对具体对象的判断。"
                        "如果 recent_messages 不为空，这是连续追问；必须承接上一轮已经说过的判断，"
                        "不要重复上一轮开场、不要重新从“这个方向可以看/不能重注”开始。"
                    ),
                    "rewrite_instruction": rewrite_instruction or "",
                },
                ensure_ascii=False,
            ),
        },
    ]


def check_industry_answer(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    answer: IndustryExpertAnswer,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    gateway: LLMGateway | None = None,
) -> IndustryExpertQA:
    gateway = gateway or LLMGateway()
    data = gateway.call_json(
        [
            {"role": "system", "content": load_prompt("industry_qa_guard")},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_message": user_message,
                        "understanding": understanding.model_dump(),
                        "answer": answer.model_dump(),
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "industry_qa_guard",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return IndustryExpertQA.model_validate(data)
