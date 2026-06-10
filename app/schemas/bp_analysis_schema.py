from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DimensionScore(BaseModel):
    dimension: str
    score: int
    reason: str
    evidence: str


class TopProblem(BaseModel):
    problem: str
    severity: str
    why_it_matters: str
    source_pages: list[int] = Field(default_factory=list)
    suggestion: str


class RevisionSuggestion(BaseModel):
    page_or_section: str
    current_problem: str
    suggested_revision: str
    example: str


class FeasibilityDisconfirmationTest(BaseModel):
    hypothesis: str = ""
    disconfirming_signal: str = ""
    validation_method: str = ""
    evidence_required: str = ""


class BPProjectFeasibility(BaseModel):
    project_type: str = "general_project"
    evidence_level: str = "insufficient"
    feasibility_level: str = "信息不足，无法判断"
    one_sentence_judgment: str = ""
    core_thesis: str = ""
    key_assumption: str = ""
    primary_uncertainties: list[str] = Field(default_factory=list)
    disconfirmation_tests: list[FeasibilityDisconfirmationTest] = Field(default_factory=list)
    evidence_standards: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)


class BPAnalysis(BaseModel):
    overall_score: float
    overall_judgment: str
    dimension_scores: list[DimensionScore] = Field(default_factory=list)
    top_problems: list[TopProblem] = Field(default_factory=list)
    bp_revision_suggestions: list[RevisionSuggestion] = Field(default_factory=list)
    project_feasibility: BPProjectFeasibility = Field(default_factory=BPProjectFeasibility)
    founder_questions: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)


class BPAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    project_id: str
    file_id: str | None = None
    celery_task_id: str | None = None
    overall_score: float | None = None
    status: str
    analysis_json: dict[str, Any] | None = None
    analysis_markdown: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class BPAnalysisStartResponse(BaseModel):
    analysis: BPAnalysisOut
    task_id: str | None = None
    next_action: str = "poll_analysis"
