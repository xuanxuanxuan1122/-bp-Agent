from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.storage.models import ConvertedFileAsset, FileAsset


class ConvertedFileService:
    def save_markdown(
        self,
        db: Session,
        *,
        source_file: FileAsset,
        markdown: str,
        meta: dict | None = None,
    ) -> ConvertedFileAsset:
        text = markdown.strip()
        if not text:
            raise ValueError("Converted markdown is empty.")

        settings = get_settings()
        settings.converted_dir.mkdir(parents=True, exist_ok=True)
        converted_id = str(uuid4())
        storage_path = settings.converted_dir / f"{converted_id}.md"
        storage_path.write_text(text, encoding="utf-8")

        payload = text.encode("utf-8")
        converted = ConvertedFileAsset(
            id=converted_id,
            user_id=source_file.user_id,
            source_file_id=source_file.id,
            conversion_type="markdown",
            file_type="md",
            content_type="text/markdown; charset=utf-8",
            file_size=len(payload),
            storage_url=str(storage_path),
            checksum=sha256(payload).hexdigest(),
            status="success",
            meta=meta or {},
        )
        db.add(converted)
        db.flush()
        return converted

    def list_for_source_file(
        self,
        db: Session,
        *,
        source_file_id: str,
        user_id: str,
    ) -> list[ConvertedFileAsset]:
        source_file = db.get(FileAsset, source_file_id)
        if source_file is None or source_file.user_id != user_id:
            raise ValueError("File not found.")
        return (
            db.query(ConvertedFileAsset)
            .filter(ConvertedFileAsset.source_file_id == source_file_id, ConvertedFileAsset.user_id == user_id)
            .order_by(ConvertedFileAsset.created_at.desc())
            .all()
        )

    def get_converted_file(
        self,
        db: Session,
        *,
        converted_file_id: str,
        user_id: str,
    ) -> ConvertedFileAsset:
        converted = db.get(ConvertedFileAsset, converted_file_id)
        if converted is None or converted.user_id != user_id:
            raise ValueError("Converted file not found.")
        return converted
