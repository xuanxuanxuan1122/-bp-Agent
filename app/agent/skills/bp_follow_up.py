import json

from sqlalchemy.orm import Session

from app.agent.prompt_loader import load_prompt
from app.llm.llm_gateway import LLMGateway
from app.utils.text_utils import join_page_texts


def answer_bp_follow_up(
    user_message: str,
    *,
    project_profile: dict,
    latest_analysis: dict | None,
    parsed_pages: list[dict],
    db: Session,
    user_id: str,
    conversation_id: str | None = None,
    gateway: LLMGateway | None = None,
) -> str:
    gateway = gateway or LLMGateway()
    context_text = join_page_texts(parsed_pages, max_chars=12000)
    messages = [
        {"role": "system", "content": load_prompt("bp_follow_up")},
        {
            "role": "user",
            "content": (
                f"用户问题：{user_message}\n\n"
                "当前项目画像 json：\n"
                f"{json.dumps(project_profile, ensure_ascii=False)}\n\n"
                "上一次 BP 分析 json：\n"
                f"{json.dumps(latest_analysis or {}, ensure_ascii=False)}\n\n"
                "相关 BP 文本：\n"
                "<BP_CONTENT>\n"
                f"{context_text}\n"
                "</BP_CONTENT>\n\n"
                "请直接回答用户本轮问题。"
            ),
        },
    ]
    return gateway.call_text(
        messages,
        "bp_follow_up",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
