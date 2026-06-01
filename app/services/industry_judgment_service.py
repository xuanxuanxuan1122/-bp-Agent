from sqlalchemy.orm import Session

from app.agent.graphs.industry_expert_graph import expert_answer_to_legacy_judgment, run_industry_expert_graph
from app.schemas.industry_expert_schema import IndustryExpertAnswer
from app.schemas.industry_schema import IndustryJudgment
from app.storage.models import IndustryJudgment as IndustryJudgmentModel


class IndustryJudgmentService:
    def create(
        self,
        db: Session,
        *,
        subject: str,
        user_id: str,
        conversation_id: str | None = None,
        subject_hint: str | None = None,
    ) -> tuple[IndustryJudgmentModel, IndustryJudgment, str]:
        state = run_industry_expert_graph(
            user_id=user_id,
            conversation_id=conversation_id,
            user_message=subject,
            subject_hint=subject_hint,
        )
        model = _load_or_create_placeholder(db, state=state, user_id=user_id, conversation_id=conversation_id)
        parsed = _legacy_from_state(state)
        markdown = state.get("markdown") or model.judgment_markdown or ""
        return model, parsed, markdown


def _load_or_create_placeholder(
    db: Session,
    *,
    state: dict,
    user_id: str,
    conversation_id: str | None,
) -> IndustryJudgmentModel:
    judgment_id = state.get("industry_judgment_id")
    if judgment_id:
        model = db.get(IndustryJudgmentModel, judgment_id)
        if model is None or model.user_id != user_id:
            raise ValueError("Industry judgment not found.")
        return model

    understanding = state.get("industry_understanding") or {}
    markdown = state.get("markdown") or state.get("assistant_content") or "请补充你想判断的行业、赛道或创业方向。"
    model = IndustryJudgmentModel(
        user_id=user_id,
        conversation_id=conversation_id,
        industry=understanding.get("target_subject") or "未明确",
        judgment_json={
            "type": "industry_clarification",
            "understanding": understanding,
            "message": markdown,
        },
        judgment_markdown=markdown,
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    return model


def _legacy_from_state(state: dict) -> IndustryJudgment:
    if state.get("industry_expert_answer"):
        answer = IndustryExpertAnswer.model_validate(state["industry_expert_answer"])
        return expert_answer_to_legacy_judgment(answer)

    understanding = state.get("industry_understanding") or {}
    message = state.get("assistant_content") or "请补充你想判断的行业、赛道或创业方向。"
    return IndustryJudgment(
        industry=understanding.get("target_subject") or "未明确",
        judgment_level="信息不足",
        confidence="low",
        one_sentence=message,
        opportunities=[],
        risks=[],
        suitable_team="信息不足，暂时无法判断适合团队。",
        validation_questions=[message],
        suggested_entry_point="请先补充具体行业、赛道、项目方向或目标客户。",
        final_suggestion=message,
    )
