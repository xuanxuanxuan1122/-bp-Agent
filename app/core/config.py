import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


class Settings:
    def __init__(self) -> None:
        self.app_name = "别有锋魏 AI 分身后端"
        self.database_url: str = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_DSN") or "sqlite:///./data/app.db"
        self.postgres_dsn: str | None = os.getenv("POSTGRES_DSN")
        self.langgraph_checkpoint_dsn: str | None = os.getenv("LANGGRAPH_CHECKPOINT_DSN") or os.getenv("POSTGRES_DSN")
        self.redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.celery_task_always_eager: bool = os.getenv("CELERY_TASK_ALWAYS_EAGER", "false").lower() == "true"
        self.celery_fallback_to_sync: bool = os.getenv("CELERY_FALLBACK_TO_SYNC", "true").lower() == "true"
        self.langfuse_public_key: str | None = os.getenv("LANGFUSE_PUBLIC_KEY")
        self.langfuse_secret_key: str | None = os.getenv("LANGFUSE_SECRET_KEY")
        self.langfuse_host: str = os.getenv("LANGFUSE_HOST", "http://localhost:3000")
        self.upload_dir: Path = Path(os.getenv("UPLOAD_DIR", "./data/uploads"))
        self.converted_dir: Path = Path(os.getenv("CONVERTED_DIR", "./data/converted"))
        self.max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "50"))
        self.deepseek_api_key: str | None = os.getenv("DEEPSEEK_API_KEY")
        self.deepseek_base_url: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        self.deepseek_anthropic_base_url: str = os.getenv(
            "DEEPSEEK_ANTHROPIC_BASE_URL",
            "https://api.deepseek.com/anthropic",
        )
        self.deepseek_model: str = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
        self.deepseek_stream_model: str = os.getenv("DEEPSEEK_STREAM_MODEL", self.deepseek_model)
        self.deepseek_fallback_model: str = os.getenv("DEEPSEEK_FALLBACK_MODEL", "deepseek-chat")
        self.deepseek_search_model: str = os.getenv("DEEPSEEK_SEARCH_MODEL", self.deepseek_model)
        self.deepseek_web_search_enabled: bool = os.getenv("DEEPSEEK_WEB_SEARCH_ENABLED", "true").lower() == "true"
        self.deepseek_web_search_max_uses: int = int(os.getenv("DEEPSEEK_WEB_SEARCH_MAX_USES", "3"))
        self.deepseek_timeout_seconds: float = float(os.getenv("DEEPSEEK_TIMEOUT_SECONDS", "25"))
        self.qwen_vision_enabled: bool = os.getenv("QWEN_VISION_ENABLED", "true").lower() == "true"
        self.qwen_api_key: str | None = os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
        self.qwen_vision_base_url: str = os.getenv(
            "QWEN_VISION_BASE_URL",
            "https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
        self.qwen_vision_flash_model: str = os.getenv("QWEN_VISION_FLASH_MODEL", "qwen3-vl-flash")
        self.qwen_vision_plus_model: str = os.getenv("QWEN_VISION_PLUS_MODEL", "qwen3-vl-plus")
        self.qwen_vision_ocr_model: str = os.getenv("QWEN_VISION_OCR_MODEL", self.qwen_vision_flash_model)
        self.qwen_vision_max_pages: int = int(os.getenv("QWEN_VISION_MAX_PAGES", "12"))
        self.qwen_vision_timeout_seconds: float = float(os.getenv("QWEN_VISION_TIMEOUT_SECONDS", "40"))
        self.qwen_vision_image_dpi: int = int(os.getenv("QWEN_VISION_IMAGE_DPI", "160"))
        self.qwen_vision_min_text_chars: int = int(os.getenv("QWEN_VISION_MIN_TEXT_CHARS", "160"))
        self.weifeng_expert_execution_mode: str = os.getenv("WEIFENG_EXPERT_EXECUTION_MODE", "auto").lower()
        self.prompt_dir: Path = Path(__file__).resolve().parents[1] / "prompts"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.converted_dir.mkdir(parents=True, exist_ok=True)
    Path("data").mkdir(parents=True, exist_ok=True)
    return settings
