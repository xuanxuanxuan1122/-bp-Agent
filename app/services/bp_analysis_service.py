from sqlalchemy import desc
from sqlalchemy.orm import Session
from threading import Thread

from app.agent.graphs.bp_graph import mark_analysis_failed, run_bp_analysis_graph
from app.core.config import get_settings
from app.storage.models import BPAnalysis as BPAnalysisModel
from app.storage.models import Conversation, Project


class BPAnalysisService:
    def start_analysis(self, db: Session, *, project_id: str, user_id: str) -> BPAnalysisModel:
        project = db.get(Project, project_id)
        if project is None or project.user_id != user_id:
            raise ValueError("Project not found.")
        analysis = BPAnalysisModel(
            user_id=user_id,
            project_id=project.id,
            file_id=project.source_file_id,
            status="pending",
        )
        db.add(analysis)
        if project.conversation_id:
            conversation = db.get(Conversation, project.conversation_id)
            if conversation and conversation.user_id == user_id:
                conversation.status = "bp_analyzing"
        db.commit()
        db.refresh(analysis)
        return analysis

    def enqueue_analysis(self, db: Session, *, analysis_id: str) -> str:
        from app.workers.tasks import run_bp_analysis_task

        settings = get_settings()
        try:
            async_result = run_bp_analysis_task.delay(analysis_id)
            task_id = str(async_result.id)
        except Exception as exc:
            if not settings.celery_fallback_to_sync:
                self._mark_failed(db, analysis_id=analysis_id, error=f"Failed to enqueue analysis task: {exc}")
                raise
            task_id = self._start_local_analysis_thread(analysis_id)

        analysis = db.get(BPAnalysisModel, analysis_id)
        if analysis:
            analysis.celery_task_id = task_id
            db.commit()
            db.refresh(analysis)
        return task_id

    def get_analysis(self, db: Session, *, analysis_id: str, user_id: str) -> BPAnalysisModel:
        analysis = db.get(BPAnalysisModel, analysis_id)
        if analysis is None or analysis.user_id != user_id:
            raise ValueError("Analysis not found.")
        return analysis

    def latest_for_project(self, db: Session, *, project_id: str, user_id: str) -> BPAnalysisModel | None:
        return (
            db.query(BPAnalysisModel)
            .filter(BPAnalysisModel.project_id == project_id, BPAnalysisModel.user_id == user_id)
            .order_by(desc(BPAnalysisModel.created_at))
            .first()
        )

    @staticmethod
    def _mark_failed(db: Session, *, analysis_id: str, error: str) -> None:
        analysis = db.get(BPAnalysisModel, analysis_id)
        if analysis is None:
            return
        analysis.status = "failed"
        analysis.error_message = error
        db.commit()
        db.refresh(analysis)

    def _start_local_analysis_thread(self, analysis_id: str) -> str:
        task_id = f"local-thread:{analysis_id}"
        thread = Thread(
            target=_run_local_analysis_thread,
            args=(analysis_id,),
            name=f"bp-analysis-{analysis_id[:8]}",
            daemon=True,
        )
        thread.start()
        return task_id


def run_bp_analysis_task(analysis_id: str) -> None:
    run_bp_analysis_graph(analysis_id)


def _run_local_analysis_thread(analysis_id: str) -> None:
    try:
        run_bp_analysis_graph(analysis_id)
    except Exception as exc:
        mark_analysis_failed(analysis_id, str(exc))
