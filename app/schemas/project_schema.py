from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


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
