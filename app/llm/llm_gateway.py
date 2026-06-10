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
        model = self.settings.deepseek_model
        payload = self._build_payload(messages, task_type, stream=stream, json_output=json_output, model=model)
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
                response = self._create_chat_completion_with_fallback(
                    payload,
                    primary_model=model,
                    allow_fallback=not stream,
                )
                model = response["model_used"]
                if response["fallback_error"]:
                    error = response["fallback_error"]
                completion = response["completion"]
                content = completion.choices[0].message.content or ""
                usage = getattr(completion, "usage", None)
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
                model=model,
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
        model = self.settings.deepseek_stream_model
        payload = self._build_payload(messages, task_type, stream=True, json_output=False, model=model)
        started = perf_counter()
        status = "success"
        error = None
        content_parts: list[str] = []
        try:
            with get_tracer().generation(
                f"llm:{task_type}:stream",
                input_data={"messages": messages, "stream": True},
                metadata={"task_type": task_type, "conversation_id": conversation_id, "user_id": user_id},
                model=model,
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
                model=model,
                input_tokens=None,
                output_tokens=None,
                latency_ms=latency_ms,
                status=status,
                error=error,
            )

    def search_web_summary(
        self,
        query: str,
        *,
        db: Session | None = None,
        user_id: str | None = None,
        conversation_id: str | None = None,
        prompt_version: str | None = "v1",
    ) -> dict[str, Any]:
        if not self.settings.deepseek_web_search_enabled:
            return {
                "used": False,
                "provider": "deepseek_web_search",
                "query": query,
                "summary": "",
                "reason": "DeepSeek web search is disabled.",
            }

        payload = {
            "model": self.settings.deepseek_search_model,
            "max_tokens": 1200,
            "system": (
                "你是行业分析 Agent 的公开资料检索助手。请在需要时使用 web_search，"
                "只总结和用户问题直接相关的公开信息。不要做投资结论。"
                "输出中文，包含：公开资料要点、可引用来源线索、仍需验证的信息。"
            ),
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                f"请联网搜索并总结这个问题的公开资料证据：{query}\n"
                                "要求：最多保留 3-5 条高价值证据，优先政策、官方资料、公司官网、主流媒体或行业报告。"
                            ),
                        }
                    ],
                }
            ],
            "tools": [
                {
                    "type": "web_search_20250305",
                    "name": "web_search",
                    "max_uses": self.settings.deepseek_web_search_max_uses,
                }
            ],
            "tool_choice": {"type": "auto"},
        }
        started = perf_counter()
        status = "success"
        error = None
        try:
            with get_tracer().generation(
                "llm:deepseek_web_search",
                input_data={"query": query, "payload": payload},
                metadata={"task_type": "deepseek_web_search", "conversation_id": conversation_id, "user_id": user_id},
                model=self.settings.deepseek_search_model,
            ) as generation:
                response = self._client().create_anthropic_message(**payload)
                summary = self._extract_anthropic_text(response)
                generation.update(output=summary)
                return {
                    "used": bool(summary.strip()),
                    "provider": "deepseek_web_search",
                    "query": query,
                    "summary": summary.strip(),
                    "raw_content_types": [
                        block.get("type")
                        for block in response.get("content", [])
                        if isinstance(block, dict) and block.get("type")
                    ],
                }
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
                task_type="deepseek_web_search",
                prompt_version=prompt_version,
                model=self.settings.deepseek_search_model,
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

    def _create_chat_completion_with_fallback(
        self,
        payload: dict[str, Any],
        *,
        primary_model: str,
        allow_fallback: bool,
    ) -> dict[str, Any]:
        try:
            return {
                "completion": self._client().create_chat_completion(**payload),
                "model_used": primary_model,
                "fallback_error": None,
            }
        except Exception as exc:
            fallback_model = self.settings.deepseek_fallback_model
            if not allow_fallback or not fallback_model or fallback_model == primary_model:
                raise
            fallback_payload = {**payload, "model": fallback_model}
            return {
                "completion": self._client().create_chat_completion(**fallback_payload),
                "model_used": fallback_model,
                "fallback_error": f"primary_model_failed:{primary_model}:{exc}",
            }

    @staticmethod
    def _extract_anthropic_text(response: dict[str, Any]) -> str:
        parts: list[str] = []
        for block in response.get("content", []):
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text" and block.get("text"):
                parts.append(str(block["text"]))
            elif block.get("type") == "web_search_tool_result":
                content = block.get("content")
                if isinstance(content, str):
                    parts.append(content)
                elif isinstance(content, list):
                    for item in content:
                        if isinstance(item, dict):
                            title = item.get("title") or ""
                            url = item.get("url") or ""
                            text = item.get("text") or item.get("content") or ""
                            line = " ".join(part for part in [title, url, text] if part)
                            if line:
                                parts.append(line)
        return "\n".join(parts)

    def _build_payload(
        self,
        messages: list[dict[str, str]],
        task_type: str,
        *,
        stream: bool,
        json_output: bool,
        model: str | None = None,
    ) -> dict[str, Any]:
        thinking, reasoning_effort = self._task_reasoning_config(task_type)
        payload: dict[str, Any] = {
            "model": model or self.settings.deepseek_model,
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
            "chat_router",
            "normal_chat",
            "bp_question_analyzer",
            "qa_checker",
            "industry_question_analyzer",
            "industry_answer_strategy",
            "industry_qa_guard",
        }
        high_reasoning_tasks = {
            "industry_answer_writer",
            "industry_dynamic_answer_writer",
            "industry_customer_agent",
            "industry_business_model_agent",
            "industry_risk_agent",
            "industry_investor_synthesis",
            "bp_analyzer",
            "bp_targeted_answer",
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
        model: str,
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
                model=model,
                prompt_version=prompt_version,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=latency_ms,
                status=status,
                error=error,
            )
        )
        db.commit()
