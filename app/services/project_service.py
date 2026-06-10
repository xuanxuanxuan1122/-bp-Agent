from sqlalchemy.orm import Session

from app.agent.skills.bp_project_extractor import extract_project_profile
from app.schemas.project_schema import ProjectProfile
from app.storage.models import Conversation, FileAsset, Project
from app.utils.markdown_renderer import render_project_profile


class ProjectService:
    def extract_from_file(self, db: Session, *, file_id: str, user_id: str) -> tuple[Project, ProjectProfile, str]:
        file_asset = db.get(FileAsset, file_id)
        if file_asset is None or file_asset.user_id != user_id:
            raise ValueError("File not found.")
        if file_asset.parse_status != "success" or not file_asset.parsed_json:
            raise ValueError("File must be parsed successfully before project extraction.")

        pages = file_asset.parsed_json.get("pages", [])
        profile = extract_project_profile(
            pages,
            file_name=file_asset.original_name or file_asset.id,
            db=db,
            user_id=user_id,
            conversation_id=file_asset.conversation_id,
            markdown_context=_usable_markdown(file_asset.parsed_json),
        )
        project = Project(
            user_id=user_id,
            conversation_id=file_asset.conversation_id,
            source_file_id=file_asset.id,
            project_name=profile.project_name,
            industry=profile.industry,
            one_liner=profile.one_liner,
            profile=profile.model_dump(),
        )
        db.add(project)
        db.commit()
        db.refresh(project)

        if file_asset.conversation_id:
            conversation = db.get(Conversation, file_asset.conversation_id)
            if conversation and conversation.user_id == user_id:
                conversation.current_project_id = project.id
                conversation.current_file_id = file_asset.id
                conversation.status = "project_profile_ready"
                db.commit()

        return project, profile, render_project_profile(profile)

    def get_project(self, db: Session, *, project_id: str, user_id: str) -> Project:
        project = db.get(Project, project_id)
        if project is None or project.user_id != user_id:
            raise ValueError("Project not found.")
        return project


def _usable_markdown(parsed_json: dict | None) -> str | None:
    if not parsed_json or parsed_json.get("markdown_parse_status") != "success":
        return None
    return parsed_json.get("full_markdown") or None
