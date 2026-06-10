from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.graphs import conversation_graph
from app.agent.skills.bp_context_retriever import retrieve_bp_context
from app.agent.skills.bp_question_analyzer import analyze_bp_question
from app.main import app
from app.schemas.project_schema import ProjectProfile
from app.storage.database import Base, get_db
from app.storage.models import BPAnalysis, Conversation, FileAsset, Message, Project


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


def test_bp_question_analyzer_classifies_targeted_and_full_diagnosis():
    targeted = analyze_bp_question("这份 BP 的商业模式讲得通吗？")
    full = analyze_bp_question("帮我完整诊断一下这份 BP")
    rewrite = analyze_bp_question("第一页怎么改成投资人更容易懂的说法？")

    assert targeted.question_type == "bp_business_model"
    assert targeted.needs_full_analysis is False
    assert targeted.target_section == "商业模式"
    assert full.question_type == "bp_full_diagnosis"
    assert full.needs_full_analysis is True
    assert rewrite.question_type == "bp_page_rewrite"
    assert rewrite.needs_rewrite is True


def test_bp_context_retriever_matches_relevant_pages():
    pages = [
        {"page_number": 1, "possible_section": "cover", "text": "项目封面"},
        {"page_number": 5, "possible_section": "business_model", "text": "商业模式：按年订阅收费，客户为中小企业。"},
        {"page_number": 8, "possible_section": "market", "text": "市场规模和 TAM/SAM/SOM 估算。"},
    ]

    matches = retrieve_bp_context("商业模式讲得通吗？", pages)

    assert [item.page_no for item in matches] == [5]
    assert "商业模式" in matches[0].text


def test_conversation_bp_context_endpoint_returns_current_binding(api_client):
    created = api_client.post("/api/conversations", json={"title": "BP chat"}, headers={"X-User-Id": "user_a"})
    conversation_id = created.json()["id"]

    with api_client.testing_session_local() as db:
        file_asset = FileAsset(
            id="file_1",
            user_id="user_a",
            conversation_id=conversation_id,
            original_name="demo.pdf",
            file_type="pdf",
            parse_status="success",
            parsed_json={
                "file_id": "file_1",
                "file_name": "demo.pdf",
                "file_type": "pdf",
                "parse_status": "success",
                "page_count": 1,
                "pages": [{"page_number": 1, "possible_section": "cover", "text": "项目名称：Demo"}],
                "full_text": "项目名称：Demo",
                "full_markdown": "# Demo",
                "markdown_parse_status": "success",
                "markdown_quality": {"score": 0.8, "is_usable": True},
            },
        )
        project = Project(
            id="project_1",
            user_id="user_a",
            conversation_id=conversation_id,
            source_file_id="file_1",
            project_name="Demo",
            industry="AI",
            one_liner="AI 工具",
            profile=ProjectProfile(project_name="Demo", industry="AI", one_liner="AI 工具").model_dump(),
        )
        db.add_all([file_asset, project])
        conversation = db.get(Conversation, conversation_id)
        conversation.current_file_id = "file_1"
        conversation.current_project_id = "project_1"
        conversation.status = "project_profile_ready"
        db.commit()

    response = api_client.get(f"/api/conversations/{conversation_id}/bp-context", headers={"X-User-Id": "user_a"})
    cross_user = api_client.get(f"/api/conversations/{conversation_id}/bp-context", headers={"X-User-Id": "user_b"})

    assert response.status_code == 200
    assert cross_user.status_code == 404
    payload = response.json()
    assert payload["current_file_id"] == "file_1"
    assert payload["current_project_id"] == "project_1"
    assert payload["project_profile"]["project_name"] == "Demo"
    assert payload["parse_status"] == "success"
    assert payload["markdown_parse_status"] == "success"
    assert payload["markdown_quality"]["is_usable"] is True


def test_conversation_bp_upload_endpoint_binds_file_and_project(api_client, monkeypatch):
    created = api_client.post("/api/conversations", json={"title": "BP upload"}, headers={"X-User-Id": "user_a"})
    conversation_id = created.json()["id"]

    def fake_parse_file(self, db, *, file_id, user_id):
        file_asset = db.get(FileAsset, file_id)
        file_asset.parse_status = "success"
        file_asset.parsed_text = "项目名称：Demo\n商业模式：订阅收费"
        file_asset.parsed_json = {
            "file_id": file_id,
            "file_name": file_asset.original_name,
            "file_type": file_asset.file_type,
            "parse_status": "success",
            "page_count": 1,
            "pages": [{"page_number": 1, "possible_section": "business_model", "text": file_asset.parsed_text}],
            "full_text": file_asset.parsed_text,
        }
        db.commit()
        db.refresh(file_asset)
        return file_asset

    def fake_extract_from_file(self, db, *, file_id, user_id):
        file_asset = db.get(FileAsset, file_id)
        profile = ProjectProfile(project_name="Demo", industry="AI", one_liner="AI BP 工具")
        project = Project(
            user_id=user_id,
            conversation_id=file_asset.conversation_id,
            source_file_id=file_id,
            project_name=profile.project_name,
            industry=profile.industry,
            one_liner=profile.one_liner,
            profile=profile.model_dump(),
        )
        db.add(project)
        db.flush()
        conversation = db.get(Conversation, file_asset.conversation_id)
        conversation.current_file_id = file_id
        conversation.current_project_id = project.id
        conversation.status = "project_profile_ready"
        db.commit()
        db.refresh(project)
        return project, profile, "项目名称：Demo"

    monkeypatch.setattr("app.api.conversation_api.FileParseService.parse_file", fake_parse_file)
    monkeypatch.setattr("app.api.conversation_api.ProjectService.extract_from_file", fake_extract_from_file)

    response = api_client.post(
        f"/api/conversations/{conversation_id}/files/bp",
        files={"file": ("demo.pdf", BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
        headers={"X-User-Id": "user_a"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "bp_uploaded"
    assert payload["profile"]["project_name"] == "Demo"
    assert payload["project_id"]

    detail = api_client.get(f"/api/conversations/{conversation_id}", headers={"X-User-Id": "user_a"}).json()
    assert detail["current_file_id"] == payload["file_id"]
    assert detail["current_project_id"] == payload["project_id"]
    assert detail["status"] == "project_profile_ready"


def test_conversation_graph_routes_bp_targeted_question_with_page_evidence(monkeypatch):
    state = {
        "user_id": "user_a",
        "conversation_id": "conv_1",
        "user_message": "这份 BP 的商业模式讲得通吗？",
        "current_project_id": "project_1",
        "current_file_id": "file_1",
        "project_profile": {"project_name": "Demo", "business_model": "订阅收费"},
        "parsed_pages": [
            {"page_number": 5, "possible_section": "business_model", "text": "商业模式：按年订阅收费。"}
        ],
        "latest_analysis": None,
        "errors": [],
    }

    def fake_call_text(self, messages, task_type, **kwargs):
        assert task_type == "bp_targeted_answer"
        assert "第 5 页" in messages[-1]["content"]
        return "直接看，商业模式有雏形，但还缺少定价和复购依据。\n\n依据：第 5 页提到按年订阅收费。"

    monkeypatch.setattr(conversation_graph.LLMGateway, "call_text", fake_call_text)

    result = conversation_graph.bp_targeted_answer_node(state)

    assert result["result"]["type"] == "bp_targeted_answer"
    assert result["result"]["question"]["question_type"] == "bp_business_model"
    assert result["result"]["matched_pages"][0]["page_no"] == 5
    assert "第 5 页" in result["assistant_content"]


def test_conversation_graph_full_diagnosis_reuses_latest_analysis():
    state = {
        "user_id": "user_a",
        "conversation_id": "conv_1",
        "user_message": "完整诊断这份 BP",
        "current_project_id": "project_1",
        "current_file_id": "file_1",
        "latest_analysis_model": BPAnalysis(
            id="analysis_1",
            user_id="user_a",
            project_id="project_1",
            file_id="file_1",
            status="success",
            analysis_markdown="已有完整诊断报告",
        ),
        "errors": [],
    }

    result = conversation_graph.bp_full_diagnosis_node(state)

    assert result["result"]["type"] == "bp_full_diagnosis"
    assert result["result"]["analysis_id"] == "analysis_1"
    assert "已有完整诊断报告" in result["assistant_content"]


def test_route_from_intent_maps_bp_framework_routes():
    assert conversation_graph._route_from_intent("bp_targeted_question") == "bp_targeted_answer"
    assert conversation_graph._route_from_intent("bp_revision_request") == "bp_targeted_answer"
    assert conversation_graph._route_from_intent("bp_full_diagnosis") == "bp_full_diagnosis"
