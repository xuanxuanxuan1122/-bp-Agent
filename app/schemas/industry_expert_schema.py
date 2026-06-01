from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class IndustryQuestionUnderstanding(BaseModel):
    question_type: str = "industry_judgment"
    target_subject: str = "未明确"
    user_focus: list[str] = Field(default_factory=list)
    missing_info: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    should_ask_clarifying: bool = False
    clarifying_question: str = ""


class IndustryAnalysisPlan(BaseModel):
    target_subject: str
    core_question: str
    analysis_dimensions: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    output_focus: list[str] = Field(default_factory=list)


class IndustryOpportunityItem(BaseModel):
    point: str
    explanation: str
    implication: str = ""


class IndustryOpportunityAnalysis(BaseModel):
    opportunities: list[IndustryOpportunityItem] = Field(default_factory=list)
    suggested_entry_points: list[str] = Field(default_factory=list)
    early_validation_signals: list[str] = Field(default_factory=list)


class IndustryRiskItem(BaseModel):
    risk: str
    explanation: str
    mitigation: str = ""


class IndustryRiskAnalysis(BaseModel):
    risks: list[IndustryRiskItem] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)


class IndustryExpertAnswer(BaseModel):
    industry: str
    judgment_level: str
    confidence: str
    one_sentence: str
    reasons: list[str] = Field(default_factory=list)
    opportunities: list[IndustryOpportunityItem] = Field(default_factory=list)
    risks: list[IndustryRiskItem] = Field(default_factory=list)
    suitable_team: str
    validation_questions: list[str] = Field(default_factory=list)
    suggested_entry_point: str
    final_suggestion: str
    disclaimer: str = "以上为基于当前信息的初步判断，不构成投资建议或融资承诺。"


class IndustryExpertQA(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    passed: bool = Field(default=True, alias="pass")
    issues: list[str] = Field(default_factory=list)
    need_rewrite: bool = False
    rewrite_instruction: str = ""


class IndustryExpertResult(BaseModel):
    understanding: IndustryQuestionUnderstanding
    plan: IndustryAnalysisPlan | None = None
    opportunity_analysis: IndustryOpportunityAnalysis | None = None
    risk_analysis: IndustryRiskAnalysis | None = None
    answer: IndustryExpertAnswer | None = None
    qa: IndustryExpertQA | None = None
    markdown: str
    metadata: dict[str, Any] = Field(default_factory=dict)
