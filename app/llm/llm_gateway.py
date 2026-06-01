from __future__ import annotations

from time import perf_counter
from typing import Any, Iterator

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.llm.deepseek_client import DeepSeekClient
from app.llm.json_parser import JSONParseError, parse_json_object
from app.observability import get_tracer
from app.storage.models import LLMCall


class LLMGateway:
    def __init__(self, client: DeepSeekClient | None = None) -> None:
        self.settings = get_settings()
        self.client = client

    def call_text(
        self,
        messages: list[dict[str, str]],
        task_type: str,
        *,
        stream: bool = False,
        json_output: bool = False,
        db: Session | None = None,
        user_id: str | None = None,
        conversation_id: str | None = None,
        prompt_version: str | None = "v1",
    ) -> str:
        payload = self._build_payload(messages, task_type, stream=stream, json_output=json_output)
        started = perf_counter()
        status = "success"
        error = None
        input_tokens = None
        output_tokens = None
        try:
            with get_tracer().generation(
                f"llm:{task_type}",
                input_data={"messages": messages, "json_output": json_output, "stream": stream},
                metadata={"task_type": task_type, "conversation_id": conversation_id, "user_id": user_id},
                model=self.settings.deepseek_model,
            ) as generation:
                response = self._client().create_chat_completion(**payload)
                content = response.choices[0].message.content or ""
                usage = getattr(response, "usage", None)
                if usage:
                    input_tokens = getattr(usage, "prompt_tokens", None)
                    output_tokens = getattr(usage, "completion_tokens", None)
                generation.update(
                    output=content,
                    usage_details={
                        "prompt_tokens": input_tokens or 0,
                        "completion_tokens": output_tokens or 0,
                    },
                )
                return content
        except Exception as exc:
            status = "failed"
            error = str(exc)
            raise
        finally:
            latency_ms = int((perf_counter() - started) * 1000)
            self._record_call(
                db=db,
                user_id=user_id,
                conversation_id=conversation_id,
                task_type=task_type,
                prompt_version=prompt_version,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=latency_ms,
                status=status,
                error=error,
            )

    def call_json(
        self,
        messages: list[dict[str, str]],
        task_type: str,
        *,
        db: Session | None = None,
        user_id: str | None = None,
        conversation_id: str | None = None,
        prompt_version: str | None = "v1",
    ) -> dict[str, Any]:
        raw = self.call_text(
            messages,
            task_type,
            json_output=True,
            db=db,
            user_id=user_id,
            conversation_id=conversation_id,
            prompt_version=prompt_version,
        )
        try:
            return parse_json_object(raw)
        except JSONParseError:
            repair_messages = [
                {
                    "role": "system",
                    "content": "你是 JSON 修复器。只输出一个合法 json object，不要输出解释文字。",
                },
                {
                    "role": "user",
                    "content": f"请把以下内容修复为合法 json object：\n\n{raw}",
                },
            ]
            repaired = self.call_text(
                repair_messages,
                f"{task_type}_json_repair",
                json_output=True,
                db=db,
                user_id=user_id,
                conversation_id=conversation_id,
                prompt_version=prompt_version,
            )
            return parse_json_object(repaired)

    def stream_text(
        self,
        messages: list[dict[str, str]],
        task_type: str,
        *,
        db: Session | None = None,
        user_id: str | None = None,
        conversation_id: str | None = None,
        prompt_version: str | None = "v1",
    ) -> Iterator[str]:
        payload = self._build_payload(messages, task_type, stream=True, json_output=False)
        started = perf_counter()
        status = "success"
        error = None
        content_parts: list[str] = []
        try:
            with get_tracer().generation(
                f"llm:{task_type}:stream",
                input_data={"messages": messages, "stream": True},
                metadata={"task_type": task_type, "conversation_id": conversation_id, "user_id": user_id},
                model=self.settings.deepseek_model,
            ) as generation:
                response = self._client().create_chat_completion(**payload)
                for chunk in response:
                    delta = getattr(chunk.choices[0].delta, "content", None)
                    if not delta:
                        continue
                    content_parts.append(delta)
                    yield delta
                generation.update(output="".join(content_parts))
        except Exception as exc:
            status = "failed"
            error = str(exc)
            raise
        finally:
            latency_ms = int((perf_counter() - started) * 1000)
            self._record_call(
                db=db,
                user_id=user_id,
                conversation_id=conversation_id,
                task_type=task_type,
                prompt_version=prompt_version,
                input_tokens=None,
                output_tokens=None,
                latency_ms=latency_ms,
                status=status,
                error=error,
            )

    def _client(self) -> DeepSeekClient:
        if self.client is None:
            self.client = DeepSeekClient()
        return self.client

    def _build_payload(
        self,
        messages: list[dict[str, str]],
        task_type: str,
        *,
        stream: bool,
        json_output: bool,
    ) -> dict[str, Any]:
        thinking, reasoning_effort = self._task_reasoning_config(task_type)
        payload: dict[str, Any] = {
            "model": self.settings.deepseek_model,
            "messages": messages,
            "stream": stream,
            "extra_body": {"thinking": thinking},
        }
        if reasoning_effort:
            payload["reasoning_effort"] = reasoning_effort
        if json_output:
            payload["response_format"] = {"type": "json_object"}
        return payload

    @staticmethod
    def _task_reasoning_config(task_type: str) -> tuple[dict[str, str], str | None]:
        no_thinking_tasks = {
            "intent_router",
            "qa_checker",
            "industry_question_analyzer",
            "industry_qa_guard",
        }
        high_reasoning_tasks = {
            "industry_judge",
            "industry_analysis_planner",
            "industry_opportunity_agent",
            "industry_risk_agent",
            "industry_answer_writer",
            "bp_analyzer",
            "bp_follow_up",
            "project_extractor",
        }
        if task_type in no_thinking_tasks or task_type.endswith("_json_repair"):
            return {"type": "disabled"}, None
        if task_type in high_reasoning_tasks:
            return {"type": "enabled"}, "high"
        return {"type": "enabled"}, "high"

    def _record_call(
        self,
        *,
        db: Session | None,
        user_id: str | None,
        conversation_id: str | None,
        task_type: str,
        prompt_version: str | None,
        input_tokens: int | None,
        output_tokens: int | None,
        latency_ms: int,
        status: str,
        error: str | None,
    ) -> None:
        if db is None:
            return
        db.add(
            LLMCall(
                user_id=user_id,
                conversation_id=conversation_id,
                task_type=task_type,
                model=self.settings.deepseek_model,
                prompt_version=prompt_version,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=latency_ms,
                status=status,
                error=error,
            )
        )
        db.commit()
