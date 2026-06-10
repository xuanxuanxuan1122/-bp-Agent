from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.schemas.file_schema import ParsedPage
from app.services.file_parse_service import FileParseService
from app.storage.database import Base, get_db
from app.storage.models import ConvertedFileAsset, FileAsset


@pytest.fixture()
def api_client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        client.testing_session_local = TestingSessionLocal
        yield client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)


def test_parse_file_creates_converted_file_record_and_linked_id(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    upload_path = tmp_path / "demo.pdf"
    upload_path.write_bytes(b"%PDF-1.4 fake")
    converted_dir = tmp_path / "converted"

    def fake_parse_pdf(self, path: Path):
        return [ParsedPage(page_number=1, text="项目名称：Demo", possible_section="cover")]

    def fake_extract(self, path: Path, *, file_type: str):
        from app.services.markitdown_service import MarkdownExtraction

        return MarkdownExtraction(
            markdown="# Demo\n\n商业模式：订阅收费",
            status="success",
            quality={"score": 0.9, "is_usable": True},
        )

    monkeypatch.setattr(FileParseService, "_parse_pdf", fake_parse_pdf)
    monkeypatch.setattr("app.services.file_parse_service.MarkItDownService.extract_markdown", fake_extract)
    monkeypatch.setattr(
        "app.services.converted_file_service.get_settings",
        lambda: SimpleNamespace(converted_dir=converted_dir),
    )

    try:
        with TestingSessionLocal() as db:
            file_asset = FileAsset(
                id="file_1",
                user_id="user_a",
                original_name="demo.pdf",
                file_type="pdf",
                storage_url=str(upload_path),
                parse_status="pending",
            )
            db.add(file_asset)
            db.commit()

            parsed_asset = FileParseService().parse_file(db, file_id="file_1", user_id="user_a")
            converted = db.query(ConvertedFileAsset).one()

            assert parsed_asset.parsed_json["converted_file_id"] == converted.id
            assert parsed_asset.parsed_json["converted_storage_url"] == converted.storage_url
            assert converted.source_file_id == "file_1"
            assert converted.user_id == "user_a"
            assert converted.conversion_type == "markdown"
            assert converted.file_type == "md"
            assert Path(converted.storage_url).read_text(encoding="utf-8").startswith("# Demo")
            assert converted.file_size > 0
            assert converted.checksum
    finally:
        Base.metadata.drop_all(bind=engine)


def test_converted_files_endpoint_lists_only_current_user_records(api_client, tmp_path):
    converted_path = tmp_path / "converted.md"
    converted_path.write_text("# Demo", encoding="utf-8")
    with api_client.testing_session_local() as db:
        file_asset = FileAsset(
            id="file_1",
            user_id="user_a",
            original_name="demo.pdf",
            file_type="pdf",
            storage_url=str(tmp_path / "demo.pdf"),
            parse_status="success",
        )
        converted = ConvertedFileAsset(
            id="converted_1",
            user_id="user_a",
            source_file_id="file_1",
            conversion_type="markdown",
            file_type="md",
            content_type="text/markdown; charset=utf-8",
            file_size=converted_path.stat().st_size,
            storage_url=str(converted_path),
            checksum="abc",
            status="success",
            meta={"markdown_quality": {"is_usable": True}},
        )
        db.add_all([file_asset, converted])
        db.commit()

    ok = api_client.get("/api/files/file_1/converted-files", headers={"X-User-Id": "user_a"})
    cross_user = api_client.get("/api/files/file_1/converted-files", headers={"X-User-Id": "user_b"})

    assert ok.status_code == 200
    assert cross_user.status_code == 404
    payload = ok.json()
    assert payload[0]["id"] == "converted_1"
    assert payload[0]["source_file_id"] == "file_1"
    assert payload[0]["storage_url"] == str(converted_path)
