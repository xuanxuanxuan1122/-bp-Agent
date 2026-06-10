from datetime import datetime
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProjectProfile(BaseModel):
    project_name: str = "未提及"
    one_liner: str = "未提及"
    industry: str = "未提及"
    target_customers: list[str] = Field(default_factory=list)
    target_users: list[str] = Field(default_factory=list)
    pain_points: list[str] = Field(default_factory=list)
    solution: str = "未提及"
    product_form: str = "未提及"
    core_features: list[str] = Field(default_factory=list)
    business_model: str = "未提及"
    pricing: str = "未提及"
    competition: list[str] = Field(default_factory=list)
    advantages: list[str] = Field(default_factory=list)
    team: str = "未提及"
    current_progress: str = "未提及"
    financing_plan: str = "未提及"
    use_of_funds: str = "未提及"
    missing_info: list[str] = Field(default_factory=list)
    source_pages: dict[str, list[int]] = Field(default_factory=dict)

    @field_validator("source_pages", mode="before")
    @classmethod
    def normalize_source_pages(cls, value: Any) -> dict[str, list[int]]:
        if not isinstance(value, dict):
            return {}
        normalized: dict[str, list[int]] = {}
        for key, raw_pages in value.items():
            pages = _extract_page_numbers(raw_pages)
            if pages:
                normalized[str(key)] = pages
        return normalized


def _extract_page_numbers(value: Any) -> list[int]:
    if value is None:
        return []
    if isinstance(value, int):
        return [value] if value > 0 else []
    if isinstance(value, list):
        pages: list[int] = []
        for item in value:
            pages.extend(_extract_page_numbers(item))
        return sorted(set(pages))
    if isinstance(value, str):
        return _extract_page_numbers_from_text(value)
    return []


def _extract_page_numbers_from_text(text: str) -> list[int]:
    if not text.strip() or "未提及" in text or "无" == text.strip():
        return []

    pages: set[int] = set()
    for start_text, end_text in re.findall(r"(\d+)\s*[-~—至到]\s*(\d+)", text):
        start = int(start_text)
        end = int(end_text)
        if start <= 0 or end <= 0:
            continue
        low, high = sorted((start, end))
        pages.update(range(low, high + 1))

    text_without_ranges = re.sub(r"\d+\s*[-~—至到]\s*\d+", " ", text)
    pages.update(int(match) for match in re.findall(r"\d+", text_without_ranges))
    return sorted(page for page in pages if page > 0)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    conversation_id: str | None = None
    source_file_id: str | None = None
    project_name: str | None = None
    industry: str | None = None
    one_liner: str | None = None
    profile: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class ProjectExtractResponse(BaseModel):
    project: ProjectOut
    profile: ProjectProfile
    markdown_summary: str
