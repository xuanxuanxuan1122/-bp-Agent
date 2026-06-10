from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class BPQuestionUnderstanding(BaseModel):
    question_type: str
    target_section: str = ""
    needs_full_analysis: bool = False
    needs_rewrite: bool = False
    needs_page_reference: bool = True
    answer_focus: list[str] = Field(default_factory=list)


class BPContextSnippet(BaseModel):
    page_no: int
    section_title: str = ""
    text: str
    match_reason: str = ""


class BPConversationContextResponse(BaseModel):
    conversation_id: str
    current_file_id: str | None = None
    current_project_id: str | None = None
    status: str
    parse_status: str | None = None
    markdown_parse_status: str | None = None
    markdown_quality: dict[str, Any] | None = None
    page_count: int = 0
    project_profile: dict[str, Any] | None = None
    latest_analysis: dict[str, Any] | None = None


class BPConversationUploadResponse(BaseModel):
    type: str = "bp_uploaded"
    conversation_id: str
    file_id: str
    parse_status: str
    project_id: str | None = None
    profile: dict[str, Any] | None = None
    markdown_summary: str = ""
    suggested_questions: list[str] = Field(default_factory=list)
