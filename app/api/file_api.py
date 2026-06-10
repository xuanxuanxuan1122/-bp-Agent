from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.schemas.file_schema import ConvertedFileOut, FileOut, FileUploadResponse, ParseStatusResponse, ParsedFile
from app.services.converted_file_service import ConvertedFileService
from app.services.file_parse_service import FileParseService
from app.services.file_service import FileService
from app.services.project_service import ProjectService
from app.schemas.project_schema import ProjectExtractResponse
from app.storage.database import get_db


router = APIRouter(prefix="/api/files", tags=["files"])


@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    conversation_id: str | None = Form(default=None),
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        file_asset = await FileService().save_upload(
            db,
            upload=file,
            user_id=user_id,
            conversation_id=conversation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return FileUploadResponse(file=file_asset)


@router.post("/{file_id}/parse", response_model=FileOut)
def parse_file(
    file_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        return FileParseService().parse_file(db, file_id=file_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{file_id}/parse-status", response_model=ParseStatusResponse)
def parse_status(
    file_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        file_asset = FileService().get_file(db, file_id=file_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    parsed = ParsedFile.model_validate(file_asset.parsed_json) if file_asset.parsed_json else None
    return ParseStatusResponse(
        file_id=file_asset.id,
        parse_status=file_asset.parse_status,
        error_message=file_asset.error_message,
        parsed=parsed,
    )


@router.get("/{file_id}/converted-files", response_model=list[ConvertedFileOut])
def list_converted_files(
    file_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        return ConvertedFileService().list_for_source_file(db, source_file_id=file_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{file_id}/extract-project", response_model=ProjectExtractResponse)
def extract_project(
    file_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        project, profile, markdown = ProjectService().extract_from_file(db, file_id=file_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return ProjectExtractResponse(project=project, profile=profile, markdown_summary=markdown)
