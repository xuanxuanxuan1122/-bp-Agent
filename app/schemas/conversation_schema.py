from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ConversationCreate(BaseModel):
    title: str | None = None
    temporary: bool = False


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    current_project_id: str | None = None
    current_file_id: str | None = None
    status: str
    title: str | None = None
    is_temporary: bool = False
    created_at: datetime
    updated_at: datetime


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=120)


class ConversationContextOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    conversation_id: str
    active_subject: str | None = None
    user_goal: str | None = None
    current_task_type: str | None = None
    current_route: str | None = None
    confirmed_facts: list[Any] | None = None
    assumptions: list[Any] | None = None
    pending_questions: list[Any] | None = None
    context_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class ConversationCloseResponse(BaseModel):
    conversation_id: str
    temporary: bool
    cleared: bool
    deleted_counts: dict[str, int]


class MessageCreate(BaseModel):
    content: str


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    user_id: str | None = None
    role: str
    content: str | None = None
    message_type: str = "text"
    meta: dict[str, Any] | None = None
    created_at: datetime


class MessageResponse(BaseModel):
    conversation: ConversationOut
    user_message: MessageOut
    assistant_message: MessageOut
    result: dict[str, Any] | None = None
