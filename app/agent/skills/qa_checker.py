import json
from typing import Any

from sqlalchemy.orm import Session

from app.agent.prompt_loader import load_prompt
from app.llm.llm_gateway import LLMGateway


def check_output_quality(
    *,
    task_name: str,
    source_context: dict[str, Any],
    output_json: dict[str, Any],
    db: Session,
    user_id: str,
    conversation_id: str | None = None,
    gateway: LLMGateway | None = None,
) -> dict[str, Any]:
    gateway = gateway or LLMGateway()
    messages = [
        {"role": "system", "content": load_prompt("qa_checker")},
        {
            "role": "user",
            "content": (
                f"task_name: {task_name}\n\n"
                f"source_context json:\n{json.dumps(source_context, ensure_ascii=False)}\n\n"
                f"output_json:\n{json.dumps(output_json, ensure_ascii=False)}"
            ),
        },
    ]
    return gateway.call_json(
        messages,
        "qa_checker",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )


def rewrite_structured_output(
    *,
    task_name: str,
    source_context: dict[str, Any],
    output_json: dict[str, Any],
    rewrite_instruction: str,
    output_format: dict[str, Any],
    db: Session,
    user_id: str,
    conversation_id: str | None = None,
    gateway: LLMGateway | None = None,
) -> dict[str, Any]:
    gateway = gateway or LLMGateway()
    messages = [
        {
            "role": "system",
            "content": (
                "你是结构化输出修复助手。你只能输出合法 json object。"
                "不得编造 source_context 中没有的信息；只按 rewrite_instruction 修复当前输出。"
            ),
        },
        {
            "role": "user",
            "content": (
                f"task_name: {task_name}\n\n"
                f"source_context json:\n{json.dumps(source_context, ensure_ascii=False)}\n\n"
                f"current_output json:\n{json.dumps(output_json, ensure_ascii=False)}\n\n"
                f"rewrite_instruction:\n{rewrite_instruction}\n\n"
                f"required_output_format json:\n{json.dumps(output_format, ensure_ascii=False)}"
            ),
        },
    ]
    return gateway.call_json(
        messages,
        f"{task_name}_rewrite",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
