from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.schemas.performance_schema import PerformanceTestRunOut, PerformanceTestStartRequest
from app.services.performance_test_service import PerformanceTestService
from app.storage.database import get_db


router = APIRouter(prefix="/api/performance-tests", tags=["performance-tests"])


@router.post("/start", response_model=PerformanceTestRunOut)
def start_performance_test(
    payload: PerformanceTestStartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    service = PerformanceTestService()
    run = service.start(db, user_id=user_id, payload=payload)
    background_tasks.add_task(service.execute, run.id)
    return _to_response(run)


@router.get("/{run_id}", response_model=PerformanceTestRunOut)
def get_performance_test(
    run_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        run = PerformanceTestService().get(db, run_id=run_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _to_response(run)


def _to_response(run) -> PerformanceTestRunOut:
    data = PerformanceTestRunOut.model_validate(run)
    data.metrics = run.metrics_json
    return data
