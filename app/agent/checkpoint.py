from __future__ import annotations

from functools import lru_cache

from app.core.config import get_settings


@lru_cache
def get_langgraph_checkpointer():
    settings = get_settings()
    dsn = settings.langgraph_checkpoint_dsn
    if settings.database_url.startswith("sqlite") or not dsn or dsn.startswith("sqlite"):
        return None
    try:
        from langgraph.checkpoint.postgres import PostgresSaver

        manager = PostgresSaver.from_conn_string(dsn)
        checkpointer = manager.__enter__()
        try:
            checkpointer.setup()
        except Exception:
            pass
        return checkpointer
    except Exception:
        return None
