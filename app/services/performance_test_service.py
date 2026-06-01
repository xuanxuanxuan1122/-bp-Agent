from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from statistics import mean
from time import perf_counter

from sqlalchemy.orm import Session

from app.schemas.performance_schema import PerformanceTestStartRequest
from app.services.conversation_service import ConversationService
from app.storage.database import SessionLocal
from app.storage.models import Conversation, Message, PerformanceTestRun, utc_now


@dataclass(frozen=True)
class WorkerResult:
    conversation_id: str
    success_count: int
    error_count: int
    latencies_ms: list[int]
    errors: list[str]
    cleaned: bool


class PerformanceTestService:
    """Runs temporary backend-only performance checks without calling the LLM."""

    def start(self, db: Session, *, user_id: str, payload: PerformanceTestStartRequest) -> PerformanceTestRun:
        concurrency = min(payload.concurrency, payload.total_requests)
        run = PerformanceTestRun(
            user_id=user_id,
            name=payload.name,
            scenario=payload.scenario,
            status="pending",
            total_requests=payload.total_requests,
            concurrency=concurrency,
            auto_cleanup=payload.auto_cleanup,
            config_json={
                "scenario": payload.scenario,
                "total_requests": payload.total_requests,
                "concurrency": concurrency,
                "auto_cleanup": payload.auto_cleanup,
                "llm_calls": False,
            },
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    def get(self, db: Session, *, run_id: str, user_id: str) -> PerformanceTestRun:
        run = db.get(PerformanceTestRun, run_id)
        if run is None or run.user_id != user_id:
            raise ValueError("Performance test run not found.")
        return run

    def execute(self, run_id: str) -> None:
        with SessionLocal() as db:
            run = db.get(PerformanceTestRun, run_id)
            if run is None:
                return
            run.status = "running"
            run.started_at = utc_now()
            db.commit()

        started = perf_counter()
        try:
            results = self._execute_message_write(run_id)
            duration_ms = max(int((perf_counter() - started) * 1000), 1)
            metrics = self._build_metrics(results, duration_ms)
            with SessionLocal() as db:
                run = db.get(PerformanceTestRun, run_id)
                if run is None:
                    return
                run.status = "success" if metrics["error_count"] == 0 else "failed"
                run.metrics_json = metrics
                run.error_message = "\n".join(metrics.get("errors", [])) or None
                run.finished_at = utc_now()
                db.commit()
        except Exception as exc:
            with SessionLocal() as db:
                run = db.get(PerformanceTestRun, run_id)
                if run is None:
                    return
                run.status = "failed"
                run.error_message = str(exc)
                run.finished_at = utc_now()
                db.commit()

    def _execute_message_write(self, run_id: str) -> list[WorkerResult]:
        with SessionLocal() as db:
            run = db.get(PerformanceTestRun, run_id)
            if run is None:
                return []
            request_counts = self._split_work(run.total_requests, run.concurrency)
            user_id = run.user_id
            auto_cleanup = run.auto_cleanup

        results: list[WorkerResult] = []
        with ThreadPoolExecutor(max_workers=len(request_counts)) as executor:
            futures = [
                executor.submit(
                    self._run_worker,
                    user_id=user_id,
                    run_id=run_id,
                    worker_index=index,
                    request_count=request_count,
                    auto_cleanup=auto_cleanup,
                )
                for index, request_count in enumerate(request_counts)
            ]
            for future in as_completed(futures):
                results.append(future.result())
        return results

    def _run_worker(
        self,
        *,
        user_id: str,
        run_id: str,
        worker_index: int,
        request_count: int,
        auto_cleanup: bool,
    ) -> WorkerResult:
        latencies_ms: list[int] = []
        errors: list[str] = []
        success_count = 0
        conversation_id = ""
        cleaned = False
        with SessionLocal() as db:
            conversation = Conversation(
                user_id=user_id,
                title=f"perf:{run_id}:{worker_index}",
                status="performance_testing",
                is_temporary=True,
            )
            db.add(conversation)
            db.commit()
            db.refresh(conversation)
            conversation_id = conversation.id

            for index in range(request_count):
                started = perf_counter()
                try:
                    db.add(
                        Message(
                            conversation_id=conversation_id,
                            user_id=user_id,
                            role="user",
                            content=f"perf request {worker_index}-{index}",
                            message_type="perf_test",
                        )
                    )
                    db.add(
                        Message(
                            conversation_id=conversation_id,
                            user_id=user_id,
                            role="assistant",
                            content=f"perf response {worker_index}-{index}",
                            message_type="perf_test",
                            meta={"run_id": run_id, "worker_index": worker_index},
                        )
                    )
                    db.commit()
                    success_count += 1
                except Exception as exc:
                    db.rollback()
                    errors.append(str(exc))
                finally:
                    latencies_ms.append(int((perf_counter() - started) * 1000))

            if auto_cleanup:
                ConversationService().close(db, conversation_id=conversation_id, user_id=user_id)
                cleaned = True

        return WorkerResult(
            conversation_id=conversation_id,
            success_count=success_count,
            error_count=request_count - success_count,
            latencies_ms=latencies_ms,
            errors=errors[:5],
            cleaned=cleaned,
        )

    @staticmethod
    def _split_work(total_requests: int, concurrency: int) -> list[int]:
        base = total_requests // concurrency
        remainder = total_requests % concurrency
        return [base + (1 if index < remainder else 0) for index in range(concurrency)]

    @staticmethod
    def _build_metrics(results: list[WorkerResult], duration_ms: int) -> dict:
        latencies = [latency for result in results for latency in result.latencies_ms]
        sorted_latencies = sorted(latencies)
        p95_index = int((len(sorted_latencies) - 1) * 0.95) if sorted_latencies else 0
        success_count = sum(result.success_count for result in results)
        error_count = sum(result.error_count for result in results)
        return {
            "total_requests": success_count + error_count,
            "success_count": success_count,
            "error_count": error_count,
            "duration_ms": duration_ms,
            "throughput_per_second": round(success_count / (duration_ms / 1000), 2),
            "min_latency_ms": min(latencies) if latencies else 0,
            "avg_latency_ms": round(mean(latencies), 2) if latencies else 0,
            "p95_latency_ms": sorted_latencies[p95_index] if sorted_latencies else 0,
            "max_latency_ms": max(latencies) if latencies else 0,
            "temporary_conversations_created": len(results),
            "temporary_conversations_cleaned": sum(1 for result in results if result.cleaned),
            "conversation_ids": [result.conversation_id for result in results],
            "errors": [error for result in results for error in result.errors][:10],
        }
