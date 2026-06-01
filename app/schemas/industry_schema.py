from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class IndustryJudgeRequest(BaseModel):
    industry: str | None = None
    question: str | None = None
    conversation_id: str | None = None


class Opportunity(BaseModel):
    point: str
    explanation: str


class Risk(BaseModel):
    risk: str
    explanation: str


class IndustryJudgment(BaseModel):
    industry: str
    judgment_level: str
    confidence: str
    one_sentence: str
    opportunities: list[Opportunity] = Field(default_factory=list)
    risks: list[Risk] = Field(default_factory=list)
    suitable_team: str
    validation_questions: list[str] = Field(default_factory=list)
    suggested_entry_point: str
    final_suggestion: str


class IndustryJudgmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    conversation_id: str | None = None
    industry: str | None = None
    judgment_json: dict[str, Any] | None = None
    judgment_markdown: str | None = None
    created_at: datetime


class IndustryJudgeResponse(BaseModel):
    judgment: IndustryJudgmentOut
    parsed: IndustryJudgment
    markdown: str
