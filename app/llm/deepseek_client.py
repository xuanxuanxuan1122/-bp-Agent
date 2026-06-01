from openai import OpenAI

from app.core.config import get_settings


class DeepSeekClient:
    def __init__(self) -> None:
        settings = get_settings()
        if not settings.deepseek_api_key:
            raise RuntimeError("DEEPSEEK_API_KEY is not configured.")
        self.client = OpenAI(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            timeout=settings.deepseek_timeout_seconds,
        )

    def create_chat_completion(self, **payload):
        return self.client.chat.completions.create(**payload)
