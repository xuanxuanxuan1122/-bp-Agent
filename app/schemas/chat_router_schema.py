from typing import Literal

from pydantic import BaseModel, Field


ChatTaskType = Literal[
    "industry_research",
    "startup_project_judgment",
    "business_model",
    "competition_risk",
    "entry_point",
    "validation",
    "comparison",
    "platform_usage",
    "unclear_but_related",
    "out_of_scope",
]

ChatRoute = Literal[
    "industry_expert",
    "clarification",
    "boundary_response",
    "platform_help",
    "general_startup_chat",
]

AnswerLevel = Literal["general_chat", "industry_brief", "industry_deep"]


class ChatRouteDecision(BaseModel):
    in_scope: bool = Field(description="Whether the question is within startup, industry, or project analysis scope.")
    task_type: ChatTaskType
    route: ChatRoute
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    reason: str
    target_subject: str = ""
    user_goal: str = ""
    needs_clarification: bool = False
    clarifying_question: str = ""
    answer_mode: Literal["quick", "standard", "deep"] = "quick"
    answer_level: AnswerLevel = "general_chat"
    should_suggest_deep_analysis: bool = False
    deep_analysis_reason: str = ""
    risk_level: Literal["low", "normal", "high"] = "normal"
