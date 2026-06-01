from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.schemas.industry_schema import IndustryJudgeRequest, IndustryJudgeResponse
from app.services.industry_judgment_service import IndustryJudgmentService
from app.storage.database import get_db


router = APIRouter(prefix="/api/industry", tags=["industry"])


@router.post("/judge", response_model=IndustryJudgeResponse)
def judge_industry(
    payload: IndustryJudgeRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    subject = payload.industry or payload.question
    if not subject:
        raise HTTPException(status_code=422, detail="industry or question is required.")
    try:
        model, parsed, markdown = IndustryJudgmentService().create(
            db,
            subject=subject,
            user_id=user_id,
            conversation_id=payload.conversation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return IndustryJudgeResponse(judgment=model, parsed=parsed, markdown=markdown)
