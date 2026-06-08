from __future__ import annotations

import json
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any
from uuid import uuid4


class StreamEventType(str, Enum):
    AGENT_START = "agent_start"
    AGENT_THINKING = "agent_thinking"
    CONTEXT_LOADED = "context_loaded"
    LLM_CHUNK = "llm_chunk"
    MESSAGE_SAVED = "message_saved"
    AGENT_FINISH = "agent_finish"
    ERROR = "error"


@dataclass(frozen=True)
class StreamEvent:
    type: StreamEventType
    data: dict[str, Any]
    id: str
    timestamp: float

    @classmethod
    def create(cls, event_type: StreamEventType, *, data: dict[str, Any] | None = None) -> "StreamEvent":
        return cls(
            type=event_type,
            data=data or {},
            id=f"evt_{uuid4().hex}",
            timestamp=time.time(),
        )

    def to_sse(self) -> str:
        payload = {
            "id": self.id,
            "type": self.type.value,
            "timestamp": self.timestamp,
            "data": self.data,
        }
        return f"id: {self.id}\nevent: {self.type.value}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
