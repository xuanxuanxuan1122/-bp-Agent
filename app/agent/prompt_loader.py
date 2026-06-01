from functools import lru_cache

from app.core.config import get_settings


@lru_cache
def load_prompt(name: str) -> str:
    prompt_path = get_settings().prompt_dir / f"{name}.md"
    return prompt_path.read_text(encoding="utf-8")
