from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.schemas.file_schema import ParsedFile, ParsedPage
from app.agent.skills.bp_project_extractor import extract_project_profile
from app.services.file_parse_service import FileParseService
from app.storage.database import Base
from app.storage.models import FileAsset


def _db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = TestingSessionLocal()
    return engine, db


def test_parsed_file_can_store_markdown_extraction_metadata():
    parsed = ParsedFile(
        file_id="file_1",
        file_name="demo.pdf",
        file_type="pdf",
        parse_status="success",
        page_count=1,
        pages=[ParsedPage(page_number=1, text="项目名称：Demo", possible_section="cover")],
        full_text="项目名称：Demo",
        full_markdown="# Demo\n\n项目名称：Demo",
        parse_method="pymupdf+markitdown",
        markdown_parse_status="success",
        markdown_quality={"score": 0.8, "char_count": 12, "is_usable": True},
    )

    payload = parsed.model_dump()

    assert payload["full_markdown"].startswith("# Demo")
    assert payload["parse_method"] == "pymupdf+markitdown"
    assert payload["markdown_parse_status"] == "success"
    assert payload["markdown_quality"]["is_usable"] is True


def test_file_parse_service_adds_markitdown_markdown_without_losing_pages(tmp_path, monkeypatch):
    engine, db = _db_session()
    path = tmp_path / "demo.pdf"
    path.write_text("fake pdf content", encoding="utf-8")

    file_asset = FileAsset(
        id="file_1",
        user_id="user_a",
        original_name="demo.pdf",
        file_type="pdf",
        storage_url=str(path),
        parse_status="pending",
    )
    db.add(file_asset)
    db.commit()

    def fake_parse_pdf(self, path: Path):
        return [ParsedPage(page_number=1, text="项目名称：Demo", possible_section="cover")]

    def fake_extract(self, path: Path, *, file_type: str):
        from app.services.markitdown_service import MarkdownExtraction

        return MarkdownExtraction(
            markdown="# Demo\n\n项目名称：Demo",
            status="success",
            quality={"score": 0.9, "char_count": 14, "is_usable": True},
        )

    monkeypatch.setattr(FileParseService, "_parse_pdf", fake_parse_pdf)
    monkeypatch.setattr("app.services.file_parse_service.MarkItDownService.extract_markdown", fake_extract)

    try:
        parsed_asset = FileParseService().parse_file(db, file_id="file_1", user_id="user_a")
        parsed = parsed_asset.parsed_json

        assert parsed_asset.parse_status == "success"
        assert parsed["pages"][0]["page_number"] == 1
        assert parsed["full_text"] == "项目名称：Demo"
        assert parsed["full_markdown"].startswith("# Demo")
        assert parsed["parse_method"] == "pymupdf+markitdown"
        assert parsed["markdown_parse_status"] == "success"
        assert parsed["markdown_quality"]["is_usable"] is True
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_file_parse_service_keeps_original_parse_when_markitdown_fails(tmp_path, monkeypatch):
    engine, db = _db_session()
    path = tmp_path / "demo.pdf"
    path.write_text("fake pdf content", encoding="utf-8")

    file_asset = FileAsset(
        id="file_1",
        user_id="user_a",
        original_name="demo.pdf",
        file_type="pdf",
        storage_url=str(path),
        parse_status="pending",
    )
    db.add(file_asset)
    db.commit()

    def fake_parse_pdf(self, path: Path):
        return [ParsedPage(page_number=1, text="项目名称：Demo", possible_section="cover")]

    def fake_extract(self, path: Path, *, file_type: str):
        from app.services.markitdown_service import MarkdownExtraction

        return MarkdownExtraction(markdown="", status="failed", error="markitdown failed")

    monkeypatch.setattr(FileParseService, "_parse_pdf", fake_parse_pdf)
    monkeypatch.setattr("app.services.file_parse_service.MarkItDownService.extract_markdown", fake_extract)

    try:
        parsed_asset = FileParseService().parse_file(db, file_id="file_1", user_id="user_a")
        parsed = parsed_asset.parsed_json

        assert parsed_asset.parse_status == "success"
        assert parsed["full_text"] == "项目名称：Demo"
        assert parsed["full_markdown"] == ""
        assert parsed["parse_method"] == "pymupdf"
        assert parsed["markdown_parse_status"] == "failed"
        assert parsed["markdown_error"] == "markitdown failed"
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_project_extractor_receives_markdown_context_as_auxiliary_input(monkeypatch):
    captured = {}

    def fake_call_json(self, messages, task_type, **kwargs):
        captured["content"] = messages[-1]["content"]
        return {
            "project_name": "Demo",
            "one_liner": "AI BP 工具",
            "industry": "AI",
            "target_customers": [],
            "target_users": [],
            "pain_points": [],
            "solution": "未提及",
            "product_form": "未提及",
            "core_features": [],
            "business_model": "未提及",
            "pricing": "未提及",
            "competition": [],
            "advantages": [],
            "team": "未提及",
            "current_progress": "未提及",
            "financing_plan": "未提及",
            "use_of_funds": "未提及",
            "missing_info": [],
            "source_pages": {},
        }

    monkeypatch.setattr("app.agent.skills.bp_project_extractor.LLMGateway.call_json", fake_call_json)

    profile = extract_project_profile(
        [{"page_number": 1, "possible_section": "cover", "text": "项目名称：Demo"}],
        file_name="demo.pdf",
        db=None,
        user_id="user_a",
        markdown_context="# Demo\n\n商业模式：订阅收费",
    )

    assert profile.project_name == "Demo"
    assert "<BP_MARKDOWN>" in captured["content"]
    assert "商业模式：订阅收费" in captured["content"]
    assert "页码引用仍以按页文本为准" in captured["content"]
