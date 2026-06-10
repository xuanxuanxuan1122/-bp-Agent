from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_database() -> None:
    from app.storage import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_compatibility()


def _ensure_sqlite_compatibility() -> None:
    if not settings.database_url.startswith("sqlite"):
        return
    inspector = inspect(engine)
    table_names = inspector.get_table_names()
    with engine.begin() as connection:
        if "messages" in table_names:
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_messages_user_conversation ON messages (user_id, conversation_id)")
            )
        if "conversation_summaries" in table_names:
            connection.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_conversation_summaries_user_conversation "
                    "ON conversation_summaries (user_id, conversation_id)"
                )
            )
        if "conversation_contexts" in table_names:
            connection.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_conversation_contexts_user_conversation "
                    "ON conversation_contexts (user_id, conversation_id)"
                )
            )
        if "converted_files" in table_names:
            connection.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_converted_files_user_source "
                    "ON converted_files (user_id, source_file_id)"
                )
            )
    if "conversations" in table_names:
        conversation_columns = {column["name"] for column in inspector.get_columns("conversations")}
        if "is_temporary" not in conversation_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE conversations ADD COLUMN is_temporary BOOLEAN DEFAULT 0 NOT NULL"))
    if "bp_analyses" not in table_names:
        return
    columns = {column["name"] for column in inspector.get_columns("bp_analyses")}
    if "celery_task_id" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE bp_analyses ADD COLUMN celery_task_id VARCHAR"))
