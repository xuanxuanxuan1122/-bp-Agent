from sqlalchemy.orm import Session

from app.agent.prompt_loader import load_prompt
from app.llm.llm_gateway import LLMGateway
from app.schemas.industry_schema import IndustryJudgment


def judge_industry(
    subject: str,
    *,
    db: Session,
    user_id: str,
    conversation_id: str | None = None,
    gateway: LLMGateway | None = None,
) -> IndustryJudgment:
    gateway = gateway or LLMGateway()
    messages = [
        {"role": "system", "content": load_prompt("industry_judge")},
        {"role": "user", "content": f"请判断这个行业/赛道/创业方向，并输出 json：\n\n{subject}"},
    ]
    data = gateway.call_json(
        messages,
        "industry_judge",
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    return IndustryJudgment.model_validate(data)
