from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class UserProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    display_name: str | None = None
    role: str | None = None
    company_name: str | None = None
    default_industry: str | None = None
    preferences_json: dict[str, Any] | None = None
    memory_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class UserProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    role: str | None = Field(default=None, max_length=120)
    company_name: str | None = Field(default=None, max_length=160)
    default_industry: str | None = Field(default=None, max_length=160)
    preferences_json: dict[str, Any] | None = None
    memory_json: dict[str, Any] | None = None
