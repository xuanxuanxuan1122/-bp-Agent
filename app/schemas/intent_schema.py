from pydantic import BaseModel


class IntentDecision(BaseModel):
    intent: str
    confidence: float
    extracted_subject: str | None = None
    is_industry_analysis: bool = False
    boundary_reason: str | None = None
    need_file: bool = False
    need_project_context: bool = False
    next_action: str | None = None
