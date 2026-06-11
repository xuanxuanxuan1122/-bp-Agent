from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.schemas.project_schema import ProjectProfile
from app.storage.database import Base, get_db
from app.storage.models import BPAnalysis, Conversation, FileAsset, Project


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


def test_bp_diagnosis_test_endpoint_uploads_bp_without_conversation(api_client, monkeypatch):
    threadpool_calls = []

    async def fake_run_in_threadpool(func, *args, **kwargs):
        threadpool_calls.append(getattr(func, "__name__", "anonymous"))
        return func(*args, **kwargs)

    def fake_parse_file(self, db, *, file_id, user_id):
        file_asset = db.get(FileAsset, file_id)
        file_asset.parse_status = "success"
        file_asset.parsed_text = "项目名称：Demo BP\n商业模式：订阅收费"
        file_asset.parsed_json = {
            "file_id": file_id,
            "file_name": file_asset.original_name,
            "file_type": file_asset.file_type,
            "parse_status": "success",
            "page_count": 1,
            "pages": [
                {
                    "page_number": 1,
                    "possible_section": "business_model",
                    "text": file_asset.parsed_text,
                }
            ],
            "full_text": file_asset.parsed_text,
            "full_markdown": "# Demo BP\n\n商业模式：订阅收费",
            "markdown_parse_status": "success",
            "markdown_quality": {"is_usable": True},
        }
        db.commit()
        db.refresh(file_asset)
        return file_asset

    def fake_extract_from_file(self, db, *, file_id, user_id):
        file_asset = db.get(FileAsset, file_id)
        profile = ProjectProfile(project_name="Demo BP", industry="AI", one_liner="AI BP 诊断工具")
        project = Project(
            user_id=user_id,
            conversation_id=None,
            source_file_id=file_id,
            project_name=profile.project_name,
            industry=profile.industry,
            one_liner=profile.one_liner,
            profile=profile.model_dump(),
        )
        db.add(project)
        db.commit()
        db.refresh(project)
        return project, profile, "项目名称：Demo BP"

    def fake_enqueue_analysis(self, db, *, analysis_id):
        analysis = db.get(BPAnalysis, analysis_id)
        analysis.celery_task_id = "test-task"
        db.commit()
        return "test-task"

    monkeypatch.setattr("app.services.bp_diagnosis_test_service.FileParseService.parse_file", fake_parse_file)
    monkeypatch.setattr("app.services.bp_diagnosis_test_service.ProjectService.extract_from_file", fake_extract_from_file)
    monkeypatch.setattr("app.services.bp_diagnosis_test_service.BPAnalysisService.enqueue_analysis", fake_enqueue_analysis)
    monkeypatch.setattr("app.services.bp_diagnosis_test_service.run_in_threadpool", fake_run_in_threadpool)

    response = api_client.post(
        "/api/bp-diagnosis/test",
        files={"file": ("demo.pdf", BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
        headers={"X-User-Id": "bp_test_user"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "bp_diagnosis_test_started"
    assert payload["file_id"]
    assert payload["project_id"]
    assert payload["analysis_id"]
    assert payload["task_id"] == "test-task"
    assert payload["profile"]["project_name"] == "Demo BP"
    assert payload["conversation_id"] is None
    assert threadpool_calls == ["_start_after_upload"]

    with api_client.testing_session_local() as db:
        assert db.query(Conversation).count() == 0
        file_asset = db.get(FileAsset, payload["file_id"])
        project = db.get(Project, payload["project_id"])
        assert file_asset.conversation_id is None
        assert project.conversation_id is None


def test_bp_diagnosis_test_status_returns_project_and_report(api_client):
    with api_client.testing_session_local() as db:
        profile = ProjectProfile(project_name="Demo BP", industry="AI", one_liner="AI BP 诊断工具")
        file_asset = FileAsset(
            id="file_1",
            user_id="bp_test_user",
            conversation_id=None,
            original_name="demo.pdf",
            file_type="pdf",
            parse_status="success",
            parsed_json={"page_count": 1, "markdown_parse_status": "success", "markdown_quality": {"is_usable": True}},
        )
        project = Project(
            id="project_1",
            user_id="bp_test_user",
            conversation_id=None,
            source_file_id="file_1",
            project_name=profile.project_name,
            industry=profile.industry,
            one_liner=profile.one_liner,
            profile=profile.model_dump(),
        )
        analysis = BPAnalysis(
            id="analysis_1",
            user_id="bp_test_user",
            project_id="project_1",
            file_id="file_1",
            status="success",
            overall_score=3.2,
            analysis_json={"overall_score": 3.2, "top_problems": []},
            analysis_markdown="## BP 初步分析\n\n商业模式需要补充定价。",
        )
        db.add_all([file_asset, project, analysis])
        db.commit()

    response = api_client.get(
        "/api/bp-diagnosis/test/analysis_1",
        headers={"X-User-Id": "bp_test_user"},
    )
    cross_user = api_client.get(
        "/api/bp-diagnosis/test/analysis_1",
        headers={"X-User-Id": "other_user"},
    )

    assert response.status_code == 200
    assert cross_user.status_code == 404
    payload = response.json()
    assert payload["analysis_id"] == "analysis_1"
    assert payload["analysis_status"] == "success"
    assert payload["profile"]["project_name"] == "Demo BP"
    assert payload["analysis_markdown"].startswith("## BP 初步分析")
    assert payload["markdown_parse_status"] == "success"


def test_bp_diagnosis_test_page_exposes_standalone_upload_flow():
    client = TestClient(app)
    html_response = client.get("/bp-test")
    alias_response = client.get("/bp-diagnosis")
    script_response = client.get("/bp-test.js")

    assert html_response.status_code == 200
    assert alias_response.status_code == 200
    assert html_response.headers["Cache-Control"] == "no-store"
    assert alias_response.headers["Cache-Control"] == "no-store"
    assert 'id="bpFile"' in html_response.text
    assert 'id="bpUploadBtn"' in html_response.text
    assert 'id="bpFile"' in alias_response.text
    assert 'id="bpUploadBtn"' in alias_response.text
    assert "/bp-test.js" in html_response.text
    assert "/bp-test.js" in alias_response.text

    assert script_response.status_code == 200
    assert script_response.headers["Cache-Control"] == "no-store"
    assert "/api/bp-diagnosis/test" in script_response.text
    assert "/api/bp-diagnosis/test/${analysisId}" in script_response.text
    assert "pollAnalysis" in script_response.text
    assert "function markdownToHtml" in script_response.text
    assert "report-body" in html_response.text
