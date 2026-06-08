import httpx
from openai import OpenAI

from app.core.config import get_settings


class DeepSeekClient:
    def __init__(self) -> None:
        settings = get_settings()
        if not settings.deepseek_api_key:
            raise RuntimeError("DEEPSEEK_API_KEY is not configured.")
        self.settings = settings
        self.client = OpenAI(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            timeout=settings.deepseek_timeout_seconds,
        )

    def create_chat_completion(self, **payload):
        return self.client.chat.completions.create(**payload)

    def create_anthropic_message(self, **payload) -> dict:
        url = f"{self.settings.deepseek_anthropic_base_url.rstrip('/')}/v1/messages"
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.settings.deepseek_api_key or "",
            "anthropic-version": "2023-06-01",
        }
        with httpx.Client(timeout=self.settings.deepseek_timeout_seconds) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            return response.json()
