from __future__ import annotations

from contextlib import nullcontext
from functools import lru_cache
from typing import Any

from app.core.config import get_settings


class NoopObservation:
    def update(self, **_: Any) -> None:
        return None

    def score(self, **_: Any) -> None:
        return None


class LangfuseTracer:
    def __init__(self) -> None:
        self.client = None
        settings = get_settings()
        if not settings.langfuse_public_key or not settings.langfuse_secret_key:
            return
        try:
            from langfuse import Langfuse

            self.client = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
                base_url=settings.langfuse_host,
            )
        except Exception:
            self.client = None

    def graph(self, name: str, *, input_data: dict[str, Any], metadata: dict[str, Any] | None = None):
        return self._observation(name=name, input_data=input_data, metadata=metadata, as_type="span")

    def generation(
        self,
        name: str,
        *,
        input_data: dict[str, Any],
        metadata: dict[str, Any] | None = None,
        model: str | None = None,
    ):
        return self._observation(
            name=name,
            input_data=input_data,
            metadata={**(metadata or {}), **({"model": model} if model else {})},
            as_type="generation",
        )

    def _observation(
        self,
        *,
        name: str,
        input_data: dict[str, Any],
        metadata: dict[str, Any] | None,
        as_type: str,
    ):
        if not self.client:
            return nullcontext(NoopObservation())
        try:
            return self.client.start_as_current_observation(
                name=name,
                as_type=as_type,
                input=input_data,
                metadata=metadata or {},
            )
        except Exception:
            return nullcontext(NoopObservation())

    def flush(self) -> None:
        if not self.client:
            return
        try:
            self.client.flush()
        except Exception:
            return


@lru_cache
def get_tracer() -> LangfuseTracer:
    return LangfuseTracer()
