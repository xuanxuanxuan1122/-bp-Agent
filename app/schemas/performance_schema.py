from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PerformanceTestStartRequest(BaseModel):
    name: str | None = None
    scenario: Literal["message_write"] = "message_write"
    total_requests: int = Field(default=20, ge=1, le=5000)
    concurrency: int = Field(default=1, ge=1, le=50)
    auto_cleanup: bool = True


class PerformanceTestRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    name: str | None = None
    scenario: str
    status: str
    total_requests: int
    concurrency: int
    auto_cleanup: bool
    config_json: dict | None = None
    metrics_json: dict | None = None
    metrics: dict | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
