from fastapi import UploadFile
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.schemas.bp_diagnosis_test_schema import BPDiagnosisTestStartResponse, BPDiagnosisTestStatusResponse
from app.services.bp_analysis_service import BPAnalysisService
from app.services.file_parse_service import FileParseService
from app.services.file_service import FileService
from app.services.project_service import ProjectService
from app.storage.models import BPAnalysis, FileAsset, Project


class BPDiagnosisTestService:
    async def start(
        self,
        db: Session,
        *,
        upload: UploadFile,
        user_id: str,
    ) -> BPDiagnosisTestStartResponse:
        file_asset = await FileService().save_upload(db, upload=upload, user_id=user_id, conversation_id=None)
        return await run_in_threadpool(self._start_after_upload, db, file_asset.id, user_id)

    def _start_after_upload(
        self,
        db: Session,
        file_id: str,
        user_id: str,
    ) -> BPDiagnosisTestStartResponse:
        file_asset = db.get(FileAsset, file_id)
        if file_asset is None or file_asset.user_id != user_id:
            raise ValueError("BP file not found.")

        parsed_file = FileParseService().parse_file(db, file_id=file_asset.id, user_id=user_id)
        if parsed_file.parse_status != "success":
            raise ValueError(parsed_file.error_message or "BP 文件解析失败，请换一个文件重试。")

        project, profile, markdown_summary = ProjectService().extract_from_file(
            db,
            file_id=file_asset.id,
            user_id=user_id,
        )
        analysis_service = BPAnalysisService()
        analysis = analysis_service.start_analysis(db, project_id=project.id, user_id=user_id)
        task_id = analysis_service.enqueue_analysis(db, analysis_id=analysis.id)
        db.refresh(analysis)
        db.refresh(file_asset)

        return BPDiagnosisTestStartResponse(
            file_id=file_asset.id,
            parse_status=file_asset.parse_status,
            project_id=project.id,
            profile=profile.model_dump(),
            markdown_summary=markdown_summary,
            analysis_id=analysis.id,
            analysis_status=analysis.status,
            task_id=task_id,
        )

    def get_status(
        self,
        db: Session,
        *,
        analysis_id: str,
        user_id: str,
    ) -> BPDiagnosisTestStatusResponse:
        analysis = db.get(BPAnalysis, analysis_id)
        if analysis is None or analysis.user_id != user_id:
            raise ValueError("BP diagnosis analysis not found.")

        project = db.get(Project, analysis.project_id)
        if project is None or project.user_id != user_id:
            raise ValueError("BP diagnosis project not found.")

        file_asset = db.get(FileAsset, analysis.file_id) if analysis.file_id else None
        if file_asset and file_asset.user_id != user_id:
            file_asset = None

        parsed_json = file_asset.parsed_json if file_asset and file_asset.parsed_json else {}
        return BPDiagnosisTestStatusResponse(
            file_id=file_asset.id if file_asset else None,
            file_name=file_asset.original_name if file_asset else None,
            parse_status=file_asset.parse_status if file_asset else None,
            markdown_parse_status=parsed_json.get("markdown_parse_status"),
            markdown_quality=parsed_json.get("markdown_quality"),
            project_id=project.id,
            profile=project.profile,
            analysis_id=analysis.id,
            analysis_status=analysis.status,
            overall_score=float(analysis.overall_score) if analysis.overall_score is not None else None,
            analysis_json=analysis.analysis_json,
            analysis_markdown=analysis.analysis_markdown,
            error_message=analysis.error_message,
        )
