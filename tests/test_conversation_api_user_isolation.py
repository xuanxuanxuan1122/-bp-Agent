import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.services.conversation_context_service import ConversationContextService
from app.storage.database import Base, get_db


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


def test_conversation_list_and_detail_are_scoped_to_current_user(api_client):
    created_a = api_client.post(
        "/api/conversations",
        json={"title": "A chat"},
        headers={"X-User-Id": "user_a"},
    )
    created_b = api_client.post(
        "/api/conversations",
        json={"title": "B chat"},
        headers={"X-User-Id": "user_b"},
    )
    assert created_a.status_code == 200
    assert created_b.status_code == 200
    conversation_a = created_a.json()
    conversation_b = created_b.json()

    listed_a = api_client.get("/api/conversations", headers={"X-User-Id": "user_a"})
    assert listed_a.status_code == 200
    assert [item["id"] for item in listed_a.json()] == [conversation_a["id"]]

    own_detail = api_client.get(
        f"/api/conversations/{conversation_a['id']}",
        headers={"X-User-Id": "user_a"},
    )
    cross_user_detail = api_client.get(
        f"/api/conversations/{conversation_b['id']}",
        headers={"X-User-Id": "user_a"},
    )

    assert own_detail.status_code == 200
    assert cross_user_detail.status_code == 404


def test_reset_context_endpoint_is_user_scoped(api_client):
    created = api_client.post(
        "/api/conversations",
        json={"title": "A chat"},
        headers={"X-User-Id": "user_a"},
    )
    assert created.status_code == 200
    conversation_id = created.json()["id"]

    with api_client.testing_session_local() as db:
        ConversationContextService().update(
            db,
            user_id="user_a",
            conversation_id=conversation_id,
            active_subject="AI startup coaching",
            current_route="industry_expert",
            pending_questions=["Who pays?"],
        )
        db.commit()

    cross_user_reset = api_client.post(
        f"/api/conversations/{conversation_id}/reset-context",
        headers={"X-User-Id": "user_b"},
    )
    own_reset = api_client.post(
        f"/api/conversations/{conversation_id}/reset-context",
        headers={"X-User-Id": "user_a"},
    )

    assert cross_user_reset.status_code == 404
    assert own_reset.status_code == 200
    payload = own_reset.json()
    assert payload["active_subject"] is None
    assert payload["current_route"] is None
    assert payload["pending_questions"] == []


def test_user_profile_endpoint_is_scoped_to_current_user(api_client):
    updated_a = api_client.patch(
        "/api/me/profile",
        json={"display_name": "Alice", "default_industry": "AI"},
        headers={"X-User-Id": "user_a"},
    )
    fetched_b = api_client.get("/api/me/profile", headers={"X-User-Id": "user_b"})
    fetched_a = api_client.get("/api/me/profile", headers={"X-User-Id": "user_a"})

    assert updated_a.status_code == 200
    assert fetched_b.status_code == 200
    assert fetched_a.status_code == 200
    assert fetched_a.json()["display_name"] == "Alice"
    assert fetched_b.json()["display_name"] is None
