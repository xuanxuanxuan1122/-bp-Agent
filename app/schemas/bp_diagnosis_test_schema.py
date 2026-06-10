from typing import Any

from pydantic import BaseModel


class BPDiagnosisTestStartResponse(BaseModel):
    type: str = "bp_diagnosis_test_started"
    conversation_id: None = None
    file_id: str
    parse_status: str
    project_id: str
    profile: dict[str, Any]
    markdown_summary: str = ""
    analysis_id: str
    analysis_status: str
    task_id: str | None = None
    next_action: str = "poll_analysis"


class BPDiagnosisTestStatusResponse(BaseModel):
    type: str = "bp_diagnosis_test_status"
    conversation_id: None = None
    file_id: str | None = None
    file_name: str | None = None
    parse_status: str | None = None
    markdown_parse_status: str | None = None
    markdown_quality: dict[str, Any] | None = None
    project_id: str
    profile: dict[str, Any] | None = None
    analysis_id: str
    analysis_status: str
    overall_score: float | None = None
    analysis_json: dict[str, Any] | None = None
    analysis_markdown: str | None = None
    error_message: str | None = None
