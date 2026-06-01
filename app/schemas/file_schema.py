from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ParsedPage(BaseModel):
    page_number: int
    text: str
    possible_section: str | None = None


class ParsedFile(BaseModel):
    file_id: str
    file_name: str
    file_type: str
    parse_status: str
    page_count: int
    pages: list[ParsedPage]
    full_text: str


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
