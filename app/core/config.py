import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


class Settings:
    app_name = "别有锋魏 AI 分身后端"
    database_url: str = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_DSN") or "sqlite:///./data/app.db"
    postgres_dsn: str | None = os.getenv("POSTGRES_DSN")
    langgraph_checkpoint_dsn: str | None = os.getenv("LANGGRAPH_CHECKPOINT_DSN") or os.getenv("POSTGRES_DSN")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    celery_task_always_eager: bool = os.getenv("CELERY_TASK_ALWAYS_EAGER", "false").lower() == "true"
    celery_fallback_to_sync: bool = os.getenv("CELERY_FALLBACK_TO_SYNC", "true").lower() == "true"
    langfuse_public_key: str | None = os.getenv("LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str | None = os.getenv("LANGFUSE_SECRET_KEY")
    langfuse_host: str = os.getenv("LANGFUSE_HOST", "http://localhost:3000")
    upload_dir: Path = Path(os.getenv("UPLOAD_DIR", "./data/uploads"))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "50"))
    deepseek_api_key: str | None = os.getenv("DEEPSEEK_API_KEY")
    deepseek_base_url: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    deepseek_anthropic_base_url: str = os.getenv("DEEPSEEK_ANTHROPIC_BASE_URL", "https://api.deepseek.com/anthropic")
    deepseek_model: str = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
    deepseek_search_model: str = os.getenv("DEEPSEEK_SEARCH_MODEL", os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro"))
    deepseek_web_search_enabled: bool = os.getenv("DEEPSEEK_WEB_SEARCH_ENABLED", "true").lower() == "true"
    deepseek_web_search_max_uses: int = int(os.getenv("DEEPSEEK_WEB_SEARCH_MAX_USES", "3"))
    deepseek_timeout_seconds: float = float(os.getenv("DEEPSEEK_TIMEOUT_SECONDS", "75"))
    weifeng_expert_execution_mode: str = os.getenv("WEIFENG_EXPERT_EXECUTION_MODE", "auto").lower()
    prompt_dir: Path = Path(__file__).resolve().parents[1] / "prompts"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    Path("data").mkdir(parents=True, exist_ok=True)
    return settings
