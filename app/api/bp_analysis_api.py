from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.schemas.bp_analysis_schema import BPAnalysisOut, BPAnalysisStartResponse
from app.services.bp_analysis_service import BPAnalysisService
from app.storage.database import get_db


router = APIRouter(tags=["bp-analysis"])


@router.post("/api/projects/{project_id}/analyze-bp", response_model=BPAnalysisStartResponse)
def analyze_bp(
    project_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        service = BPAnalysisService()
        analysis = service.start_analysis(db, project_id=project_id, user_id=user_id)
        task_id = service.enqueue_analysis(db, analysis_id=analysis.id)
        db.refresh(analysis)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return BPAnalysisStartResponse(analysis=analysis, task_id=task_id)


@router.get("/api/bp-analyses/{analysis_id}", response_model=BPAnalysisOut)
def get_analysis(
    analysis_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        return BPAnalysisService().get_analysis(db, analysis_id=analysis_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
