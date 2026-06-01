from __future__ import annotations

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.agent.tool_response import ToolResponse
from app.storage.models import BPAnalysis, FileAsset, Project


class ProjectContextTools:
    """Whitelist-only context tools for BP follow-up answers."""

    def __init__(self, db: Session, *, user_id: str) -> None:
        self.db = db
        self.user_id = user_id

    def read_project_profile(self, project_id: str) -> dict:
        project = self._get_project(project_id)
        return project.profile or {}

    def read_project_profile_response(self, project_id: str) -> ToolResponse:
        try:
            profile = self.read_project_profile(project_id)
        except ValueError as exc:
            return ToolResponse.error("NOT_FOUND", str(exc), context={"project_id": project_id})
        return ToolResponse.success(
            "已读取项目画像。",
            data={"profile": profile},
            context={"project_id": project_id},
        )

    def read_parsed_bp(self, file_id: str) -> list[dict]:
        file_asset = self._get_file(file_id)
        if not file_asset.parsed_json:
            return []
        return file_asset.parsed_json.get("pages", [])

    def read_parsed_bp_response(self, file_id: str) -> ToolResponse:
        try:
            pages = self.read_parsed_bp(file_id)
        except ValueError as exc:
            return ToolResponse.error("NOT_FOUND", str(exc), context={"file_id": file_id})
        status_factory = ToolResponse.success if pages else ToolResponse.partial
        return status_factory(
            "已读取 BP 解析页面。" if pages else "文件存在，但还没有可用的 BP 解析页面。",
            data={"pages": pages, "page_count": len(pages)},
            context={"file_id": file_id},
        )

    def read_bp_page(self, file_id: str, page_number: int) -> dict | None:
        for page in self.read_parsed_bp(file_id):
            if page.get("page_number") == page_number:
                return page
        return None

    def read_bp_page_response(self, file_id: str, page_number: int) -> ToolResponse:
        try:
            page = self.read_bp_page(file_id, page_number)
        except ValueError as exc:
            return ToolResponse.error("NOT_FOUND", str(exc), context={"file_id": file_id, "page_number": page_number})
        if page is None:
            return ToolResponse.partial(
                "没有找到指定页码的 BP 内容。",
                data={"page": None},
                context={"file_id": file_id, "page_number": page_number},
            )
        return ToolResponse.success(
            "已读取指定 BP 页面。",
            data={"page": page},
            context={"file_id": file_id, "page_number": page_number},
        )

    def read_latest_bp_analysis(self, project_id: str) -> dict | None:
        self._get_project(project_id)
        analysis = (
            self.db.query(BPAnalysis)
            .filter(BPAnalysis.project_id == project_id, BPAnalysis.user_id == self.user_id)
            .order_by(desc(BPAnalysis.created_at))
            .first()
        )
        return analysis.analysis_json if analysis else None

    def read_latest_bp_analysis_response(self, project_id: str) -> ToolResponse:
        try:
            analysis = self.read_latest_bp_analysis(project_id)
        except ValueError as exc:
            return ToolResponse.error("NOT_FOUND", str(exc), context={"project_id": project_id})
        if analysis is None:
            return ToolResponse.partial(
                "当前项目还没有 BP 分析结果。",
                data={"analysis": None},
                context={"project_id": project_id},
            )
        return ToolResponse.success(
            "已读取最近一次 BP 分析结果。",
            data={"analysis": analysis},
            context={"project_id": project_id},
        )

    def _get_project(self, project_id: str) -> Project:
        project = self.db.get(Project, project_id)
        if project is None or project.user_id != self.user_id:
            raise ValueError("Project not found.")
        return project

    def _get_file(self, file_id: str) -> FileAsset:
        file_asset = self.db.get(FileAsset, file_id)
        if file_asset is None or file_asset.user_id != self.user_id:
            raise ValueError("File not found.")
        return file_asset
