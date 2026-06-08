import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agent.graphs.chat_graph import _chat_thread_id
from app.agent.graphs.conversation_graph import _conversation_thread_id
from app.agent.graphs.industry_expert_graph import _industry_thread_id
from app.agent.context.conversation_memory import ConversationMemory
from app.services.conversation_context_service import ConversationContextService
from app.services.conversation_service import ConversationService
from app.services.user_profile_service import UserProfileService
from app.storage.database import Base
from app.storage.models import Conversation, ConversationContext, Message


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_load_context_only_returns_current_user_messages(db_session):
    db_session.add(Conversation(id="conv_shared", user_id="user_a", status="idle"))
    db_session.add_all(
        [
            Message(conversation_id="conv_shared", user_id="user_a", role="user", content="user a context"),
            Message(conversation_id="conv_shared", user_id="user_b", role="user", content="user b secret"),
        ]
    )
    db_session.commit()

    context = ConversationMemory(recent_message_limit=10).load_context(
        db_session,
        conversation_id="conv_shared",
        user_id="user_a",
    )

    contents = [message["content"] for message in context.recent_messages]
    assert contents == ["user a context"]


def test_maybe_compact_only_summarizes_current_user_messages(db_session):
    db_session.add(Conversation(id="conv_shared", user_id="user_a", status="idle"))
    for index in range(5):
        db_session.add(
            Message(
                conversation_id="conv_shared",
                user_id="user_a",
                role="user",
                content=f"user a message {index}",
            )
        )
    for index in range(5):
        db_session.add(
            Message(
                conversation_id="conv_shared",
                user_id="user_b",
                role="user",
                content=f"user b secret {index}",
            )
        )
    db_session.commit()

    summary = ConversationMemory(recent_message_limit=1, compact_after_messages=2).maybe_compact(
        db_session,
        conversation_id="conv_shared",
        user_id="user_a",
    )

    assert summary is not None
    assert summary.covered_message_count == 4
    assert "user b secret" not in summary.summary


def test_create_conversation_initializes_user_scoped_context(db_session):
    conversation = ConversationService().create(db_session, user_id="user_a", title="First chat")

    context = (
        db_session.query(ConversationContext)
        .filter(ConversationContext.user_id == "user_a", ConversationContext.conversation_id == conversation.id)
        .one()
    )

    assert context.active_subject is None
    assert context.current_route is None
    assert context.context_json == {}


def test_conversation_context_reset_is_user_scoped(db_session):
    conversation = ConversationService().create(db_session, user_id="user_a", title="First chat")
    service = ConversationContextService()
    service.update(
        db_session,
        user_id="user_a",
        conversation_id=conversation.id,
        active_subject="AI startup coaching",
        current_route="industry_expert",
        pending_questions=["Who pays?"],
    )
    db_session.commit()

    with pytest.raises(ValueError):
        service.reset(db_session, user_id="user_b", conversation_id=conversation.id)

    context = service.reset(db_session, user_id="user_a", conversation_id=conversation.id)

    assert context.active_subject is None
    assert context.current_route is None
    assert context.pending_questions == []


def test_user_profile_get_or_create_isolated_by_user(db_session):
    service = UserProfileService()
    user_a = service.get_or_create(db_session, user_id="user_a")
    user_a.display_name = "Alice"
    db_session.commit()

    user_b = service.get_or_create(db_session, user_id="user_b")

    assert user_b.user_id == "user_b"
    assert user_b.display_name is None


def test_langgraph_thread_ids_include_user_id():
    assert _chat_thread_id("user_a", "conv_1") == "chat:user_a:conv_1"
    assert _conversation_thread_id("user_a", "conv_1") == "conversation:user_a:conv_1"
    assert _industry_thread_id(user_id="user_a", conversation_id="conv_1", user_message="hello").startswith(
        "industry:user_a:conv_1:"
    )
