from app.agent.graphs.conversation_graph import _route_from_intent
from app.agent.skills.intent_router import classify_question_boundary


def test_identity_question_is_not_industry_analysis():
    decision = classify_question_boundary("\u6211\u662f\u8c01")

    assert decision.intent == "normal_chat"
    assert decision.is_industry_analysis is False
    assert decision.next_action == "reply_boundary_hint"


def test_capability_question_is_not_industry_analysis():
    decision = classify_question_boundary("\u4f60\u80fd\u505a\u4ec0\u4e48")

    assert decision.intent == "normal_chat"
    assert decision.is_industry_analysis is False


def test_industry_question_enters_expert_boundary():
    decision = classify_question_boundary(
        "\u0041\u0049\u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f"
    )

    assert decision.intent == "industry_judgment"
    assert decision.is_industry_analysis is True
    assert decision.next_action == "run_industry_expert"


def test_normal_chat_route_does_not_enter_industry_judge():
    assert _route_from_intent("normal_chat") == "normal_chat"


def test_project_idea_route_enters_industry_judge():
    assert _route_from_intent("project_idea_judgment") == "industry_judge"
