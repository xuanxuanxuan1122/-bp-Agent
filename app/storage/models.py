from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.storage.database import Base


def uuid_str() -> str:
    return str(uuid4())


def utc_now() -> datetime:
    return datetime.now(UTC)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)


class Conversation(Base, TimestampMixin):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    current_project_id: Mapped[str | None] = mapped_column(String, nullable=True)
    current_file_id: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, default="idle", index=True)
    title: Mapped[str | None] = mapped_column(String, nullable=True)
    is_temporary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_user_conversation", "user_id", "conversation_id"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    conversation_id: Mapped[str] = mapped_column(String, ForeignKey("conversations.id"), nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    role: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    message_type: Mapped[str] = mapped_column(String, default="text")
    meta: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class ConversationSummary(Base, TimestampMixin):
    __tablename__ = "conversation_summaries"
    __table_args__ = (Index("ix_conversation_summaries_user_conversation", "user_id", "conversation_id"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    conversation_id: Mapped[str] = mapped_column(String, ForeignKey("conversations.id"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    covered_message_id: Mapped[str | None] = mapped_column(String, ForeignKey("messages.id"), nullable=True)
    covered_message_count: Mapped[int] = mapped_column(Integer, default=0)
    meta: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)


class ConversationContext(Base, TimestampMixin):
    __tablename__ = "conversation_contexts"
    __table_args__ = (
        UniqueConstraint("user_id", "conversation_id", name="uq_conversation_context_user_conversation"),
        Index("ix_conversation_contexts_user_conversation", "user_id", "conversation_id"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(String, ForeignKey("conversations.id"), nullable=False, index=True)
    active_subject: Mapped[str | None] = mapped_column(String, nullable=True)
    user_goal: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_task_type: Mapped[str | None] = mapped_column(String, nullable=True)
    current_route: Mapped[str | None] = mapped_column(String, nullable=True)
    confirmed_facts: Mapped[list | None] = mapped_column(JSON, default=list, nullable=True)
    assumptions: Mapped[list | None] = mapped_column(JSON, default=list, nullable=True)
    pending_questions: Mapped[list | None] = mapped_column(JSON, default=list, nullable=True)
    context_json: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)


class UserProfile(Base, TimestampMixin):
    __tablename__ = "user_profiles"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(String, nullable=False, unique=True, index=True)
    display_name: Mapped[str | None] = mapped_column(String, nullable=True)
    role: Mapped[str | None] = mapped_column(String, nullable=True)
    company_name: Mapped[str | None] = mapped_column(String, nullable=True)
    default_industry: Mapped[str | None] = mapped_column(String, nullable=True)
    preferences_json: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)
    memory_json: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)


class FileAsset(Base, TimestampMixin):
    __tablename__ = "files"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    conversation_id: Mapped[str | None] = mapped_column(String, ForeignKey("conversations.id"), nullable=True, index=True)
    original_name: Mapped[str | None] = mapped_column(String, nullable=True)
    file_type: Mapped[str | None] = mapped_column(String, nullable=True)
    file_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    storage_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    parse_status: Mapped[str] = mapped_column(String, default="pending", index=True)
    parsed_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class ConvertedFileAsset(Base, TimestampMixin):
    __tablename__ = "converted_files"
    __table_args__ = (Index("ix_converted_files_user_source", "user_id", "source_file_id"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    source_file_id: Mapped[str] = mapped_column(String, ForeignKey("files.id"), nullable=False, index=True)
    conversion_type: Mapped[str] = mapped_column(String, default="markdown", nullable=False, index=True)
    file_type: Mapped[str] = mapped_column(String, default="md", nullable=False)
    content_type: Mapped[str] = mapped_column(String, default="text/markdown; charset=utf-8", nullable=False)
    file_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    storage_url: Mapped[str] = mapped_column(Text, nullable=False)
    checksum: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String, default="success", nullable=False, index=True)
    meta: Mapped[dict | None] = mapped_column("metadata", JSON, default=dict, nullable=True)


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    conversation_id: Mapped[str | None] = mapped_column(String, ForeignKey("conversations.id"), nullable=True, index=True)
    source_file_id: Mapped[str | None] = mapped_column(String, ForeignKey("files.id"), nullable=True, index=True)
    project_name: Mapped[str | None] = mapped_column(String, nullable=True)
    industry: Mapped[str | None] = mapped_column(String, nullable=True)
    one_liner: Mapped[str | None] = mapped_column(Text, nullable=True)
    profile: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class BPAnalysis(Base, TimestampMixin):
    __tablename__ = "bp_analyses"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), nullable=False, index=True)
    file_id: Mapped[str | None] = mapped_column(String, ForeignKey("files.id"), nullable=True, index=True)
    celery_task_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    overall_score: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    status: Mapped[str] = mapped_column(String, default="pending", index=True)
    analysis_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    analysis_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class IndustryJudgment(Base):
    __tablename__ = "industry_judgments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    conversation_id: Mapped[str | None] = mapped_column(String, ForeignKey("conversations.id"), nullable=True, index=True)
    industry: Mapped[str | None] = mapped_column(String, nullable=True)
    judgment_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    judgment_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class LLMCall(Base):
    __tablename__ = "llm_calls"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    conversation_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    task_type: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    model: Mapped[str | None] = mapped_column(String, nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str | None] = mapped_column(String, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class PerformanceTestRun(Base, TimestampMixin):
    __tablename__ = "performance_test_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=uuid_str)
    user_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    scenario: Mapped[str] = mapped_column(String, default="message_write", index=True)
    status: Mapped[str] = mapped_column(String, default="pending", index=True)
    total_requests: Mapped[int] = mapped_column(Integer, default=10)
    concurrency: Mapped[int] = mapped_column(Integer, default=1)
    auto_cleanup: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    metrics_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
