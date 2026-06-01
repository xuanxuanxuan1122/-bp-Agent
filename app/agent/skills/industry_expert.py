from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.agent.prompt_loader import load_prompt
from app.llm.llm_gateway import LLMGateway
from app.schemas.industry_expert_schema import (
    IndustryAnalysisPlan,
    IndustryExpertAnswer,
    IndustryExpertQA,
    IndustryOpportunityAnalysis,
    IndustryQuestionUnderstanding,
    IndustryRiskAnalysis,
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


def plan_industry_analysis(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    gateway: LLMGateway | None = None,
) -> IndustryAnalysisPlan:
    gateway = gateway or LLMGateway()
    data = gateway.call_json(
        [
            {"role": "system", "content": load_prompt("industry_analysis_planner")},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_message": user_message,
                        "understanding": understanding.model_dump(),
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "industry_analysis_planner",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return IndustryAnalysisPlan.model_validate(data)


def analyze_industry_opportunities(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    gateway: LLMGateway | None = None,
) -> IndustryOpportunityAnalysis:
    gateway = gateway or LLMGateway()
    data = gateway.call_json(
        [
            {"role": "system", "content": load_prompt("industry_opportunity_agent")},
            {
                "role": "user",
                "content": _analysis_payload(user_message, understanding, plan),
            },
        ],
        "industry_opportunity_agent",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return IndustryOpportunityAnalysis.model_validate(data)


def analyze_industry_risks(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
    opportunity_analysis: IndustryOpportunityAnalysis,
    db: Session,
    user_id: str,
    conversation_id: str | None,
    gateway: LLMGateway | None = None,
) -> IndustryRiskAnalysis:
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
                        "analysis_plan": plan.model_dump(),
                        "opportunity_analysis": opportunity_analysis.model_dump(),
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
    return IndustryRiskAnalysis.model_validate(data)


def write_industry_answer(
    *,
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
    opportunity_analysis: IndustryOpportunityAnalysis,
    risk_analysis: IndustryRiskAnalysis,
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
                        "opportunity_analysis": opportunity_analysis.model_dump(),
                        "risk_analysis": risk_analysis.model_dump(),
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


def _analysis_payload(
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
) -> str:
    return json.dumps(
        {
            "user_message": user_message,
            "understanding": understanding.model_dump(),
            "analysis_plan": plan.model_dump(),
        },
        ensure_ascii=False,
    )
