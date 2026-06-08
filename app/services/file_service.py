from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.storage.models import Conversation, FileAsset


ALLOWED_EXTENSIONS = {"pdf", "pptx", "docx"}


class FileService:
    async def save_upload(
        self,
        db: Session,
        *,
        upload: UploadFile,
        user_id: str,
        conversation_id: str | None = None,
    ) -> FileAsset:
        extension = _extract_extension(upload.filename or "")
        if extension not in ALLOWED_EXTENSIONS:
            raise ValueError("Only PDF, PPTX, and DOCX files are supported in the MVP.")
        if conversation_id:
            conversation = db.get(Conversation, conversation_id)
            if conversation is None or conversation.user_id != user_id:
                raise ValueError("Conversation not found.")

        settings = get_settings()
        file_id = str(uuid4())
        storage_path = settings.upload_dir / f"{file_id}.{extension}"
        size = await _write_upload(upload, storage_path, max_bytes=settings.max_upload_mb * 1024 * 1024)

        file_asset = FileAsset(
            id=file_id,
            user_id=user_id,
            conversation_id=conversation_id,
            original_name=upload.filename,
            file_type=extension,
            file_size=size,
            storage_url=str(storage_path),
            parse_status="pending",
        )
        db.add(file_asset)
        if conversation_id:
            conversation.current_file_id = file_id
            conversation.status = "bp_uploaded"
        db.commit()
        db.refresh(file_asset)
        return file_asset

    def get_file(self, db: Session, *, file_id: str, user_id: str) -> FileAsset:
        file_asset = db.get(FileAsset, file_id)
        if file_asset is None or file_asset.user_id != user_id:
            raise ValueError("File not found.")
        return file_asset


def _extract_extension(filename: str) -> str:
    return Path(filename).suffix.lstrip(".").lower()


async def _write_upload(upload: UploadFile, storage_path: Path, *, max_bytes: int) -> int:
    size = 0
    with storage_path.open("wb") as output:
        while True:
            chunk = await upload.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > max_bytes:
                output.close()
                storage_path.unlink(missing_ok=True)
                raise ValueError("File is larger than the configured upload limit.")
            output.write(chunk)
    await upload.close()
    return size
