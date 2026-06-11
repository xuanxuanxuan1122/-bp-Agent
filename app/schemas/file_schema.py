from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ParsedPage(BaseModel):
    page_number: int
    text: str
    possible_section: str | None = None
    native_text: str = ""
    image_count: int = 0
    needs_vision: bool = False
    vision_status: str = "not_run"
    vision_model: str | None = None
    page_type: str | None = None
    vision_confidence: str | None = None
    vision_text: str = ""
    vision_summary: str = ""
    vision_route_reason: str = ""
    vision_error: str | None = None
    business_signals: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)


class ParsedFile(BaseModel):
    file_id: str
    file_name: str
    file_type: str
    parse_status: str
    page_count: int
    pages: list[ParsedPage]
    full_text: str
    full_markdown: str = ""
    parse_method: str = ""
    markdown_parse_status: str = "not_run"
    markdown_error: str | None = None
    markdown_quality: dict[str, Any] | None = None
    vision_parse_status: str = "not_run"
    vision_quality: dict[str, Any] | None = None
    converted_file_id: str | None = None
    converted_storage_url: str | None = None


class FileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    conversation_id: str | None = None
    original_name: str | None = None
    file_type: str | None = None
    file_size: int | None = None
    storage_url: str | None = None
    parse_status: str
    parsed_json: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class FileUploadResponse(BaseModel):
    file: FileOut
    next_action: str = "parse_file"


class ParseStatusResponse(BaseModel):
    file_id: str
    parse_status: str
    error_message: str | None = None
    parsed: ParsedFile | None = None


class ConvertedFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    source_file_id: str
    conversion_type: str
    file_type: str
    content_type: str
    file_size: int | None = None
    storage_url: str
    checksum: str | None = None
    status: str
    meta: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
