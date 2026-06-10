from app.llm.llm_gateway import LLMGateway
from app.core.config import get_settings


class _FakeStreamDelta:
    content = "ok"


class _FakeStreamChoice:
    delta = _FakeStreamDelta()


class _FakeStreamChunk:
    choices = [_FakeStreamChoice()]


class _FakeDeepSeekClient:
    def __init__(self) -> None:
        self.payloads = []

    def create_chat_completion(self, **payload):
        self.payloads.append(payload)
        return iter([_FakeStreamChunk()])


class _FakeTextMessage:
    content = "fallback ok"


class _FakeTextChoice:
    message = _FakeTextMessage()


class _FakeTextResponse:
    choices = [_FakeTextChoice()]
    usage = None


class _FallbackDeepSeekClient:
    def __init__(self) -> None:
        self.payloads = []

    def create_chat_completion(self, **payload):
        self.payloads.append(payload)
        if len(self.payloads) == 1:
            raise TimeoutError("primary model timed out")
        return _FakeTextResponse()


def test_industry_question_analyzer_disables_thinking():
    thinking, effort = LLMGateway._task_reasoning_config("industry_question_analyzer")

    assert thinking == {"type": "disabled"}
    assert effort is None


def test_industry_analysis_nodes_use_high_reasoning():
    for task_type in [
        "industry_answer_writer",
        "industry_dynamic_answer_writer",
    ]:
        thinking, effort = LLMGateway._task_reasoning_config(task_type)

        assert thinking == {"type": "enabled"}
        assert effort == "high"


def test_industry_answer_strategy_disables_thinking():
    thinking, effort = LLMGateway._task_reasoning_config("industry_answer_strategy")

    assert thinking == {"type": "disabled"}
    assert effort is None


def test_stream_text_uses_configured_stream_model(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
    monkeypatch.setenv("DEEPSEEK_STREAM_MODEL", "deepseek-chat")
    get_settings.cache_clear()
    fake_client = _FakeDeepSeekClient()

    try:
        chunks = list(
            LLMGateway(client=fake_client).stream_text(
                [{"role": "user", "content": "你好"}],
                "chat_agent",
            )
        )
    finally:
        get_settings.cache_clear()

    assert chunks == ["ok"]
    assert fake_client.payloads[0]["model"] == "deepseek-chat"


def test_call_text_falls_back_to_configured_fallback_model(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
    monkeypatch.setenv("DEEPSEEK_FALLBACK_MODEL", "deepseek-chat")
    get_settings.cache_clear()
    fake_client = _FallbackDeepSeekClient()

    try:
        content = LLMGateway(client=fake_client).call_text(
            [{"role": "user", "content": "你好"}],
            "chat_agent",
        )
    finally:
        get_settings.cache_clear()

    assert content == "fallback ok"
    assert [payload["model"] for payload in fake_client.payloads] == ["deepseek-v4-pro", "deepseek-chat"]
