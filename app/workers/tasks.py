from app.agent.graphs.bp_graph import mark_analysis_failed, run_bp_analysis_graph
from app.workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    name="app.workers.tasks.run_bp_analysis_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def run_bp_analysis_task(self, analysis_id: str):
    try:
        return run_bp_analysis_graph(analysis_id)
    except Exception as exc:
        mark_analysis_failed(analysis_id, str(exc))
        raise
