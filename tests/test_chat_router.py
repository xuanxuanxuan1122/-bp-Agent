from app.agent.graphs import chat_graph
from app.agent.prompt_loader import load_prompt
from app.agent.graphs.chat_graph import _resolve_industry_subject_for_chat_state, route_after_chat_router
from app.agent.skills.chat_router import PLATFORM_HELP_QUESTION, route_chat_message
from app.llm.llm_gateway import LLMGateway
from app.schemas.chat_router_schema import ChatRouteDecision


def test_chat_route_decision_accepts_industry_expert_route():
    decision = ChatRouteDecision(
        in_scope=True,
        task_type="industry_research",
        route="industry_expert",
        confidence=0.95,
        reason="The user asks whether a concrete industry direction is worth doing.",
        target_subject="\u519c\u4e1a\u673a\u5668\u4eba",
        user_goal="\u5224\u65ad\u521b\u4e1a\u673a\u4f1a",
    )

    assert decision.route == "industry_expert"
    assert decision.target_subject == "\u519c\u4e1a\u673a\u5668\u4eba"


def test_chat_router_routes_obvious_industry_question_without_llm():
    decision = route_chat_message(
        user_message="\u519c\u4e1a\u673a\u5668\u4eba\u8fd9\u4e2a\u65b9\u5411\u600e\u4e48\u6837\uff1f",
        recent_messages=[],
    )

    assert decision.route == "industry_expert"
    assert decision.task_type == "industry_research"
    assert decision.target_subject == "\u519c\u4e1a\u673a\u5668\u4eba"
    assert decision.answer_level == "industry_brief"
    assert decision.should_suggest_deep_analysis is True


def test_chat_graph_resolves_contextual_machine_followup_to_active_subject():
    subject = _resolve_industry_subject_for_chat_state(
        {
            "conversation_context": {
                "active_subject": "智能除草机器人",
            }
        },
        ChatRouteDecision(
            in_scope=True,
            task_type="industry_research",
            route="industry_expert",
            reason="contextual follow-up",
            target_subject="那我这个机器的市场",
        ),
    )

    assert subject == "智能除草机器人"


def test_chat_router_extracts_specific_subject_before_direction_suffix():
    decision = route_chat_message(
        user_message="AI\u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f",
        recent_messages=[],
    )

    assert decision.route == "industry_expert"
    assert decision.target_subject == "AI\u521b\u4e1a\u8f85\u5bfc"
    assert decision.answer_level == "industry_brief"
    assert decision.should_suggest_deep_analysis is True


def test_chat_router_routes_explicit_deep_analysis_to_deep_level():
    decision = route_chat_message(
        user_message="帮我深度分析一下智能除草机器人这个方向，最好结合公开资料和竞品情况",
        recent_messages=[],
    )

    assert decision.route == "industry_expert"
    assert decision.answer_mode == "deep"
    assert decision.answer_level == "industry_deep"
    assert decision.should_suggest_deep_analysis is False
    assert decision.target_subject == "智能除草机器人"


def test_chat_router_contextual_deep_followup_uses_active_subject():
    decision = route_chat_message(
        user_message="继续做深度分析",
        recent_messages=[],
        conversation_context={"active_subject": "智能除草机器人"},
    )

    assert decision.route == "industry_expert"
    assert decision.answer_level == "industry_deep"
    assert decision.answer_mode == "deep"
    assert decision.target_subject == "智能除草机器人"


def test_chat_router_routes_team_entry_question_without_treating_it_as_self_intro():
    decision = route_chat_message(
        user_message="如果我是技术团队，AI创业辅导适合切哪个点？",
        recent_messages=[],
    )

    assert decision.route == "industry_expert"
    assert decision.task_type == "entry_point"
    assert decision.target_subject == "AI创业辅导"


def test_chat_router_routes_comparison_question_without_llm():
    decision = route_chat_message(
        user_message="农业机器人和AI创业辅导哪个更值得做？",
        recent_messages=[],
    )

    assert decision.route == "industry_expert"
    assert decision.task_type == "comparison"
    assert decision.target_subject == "农业机器人和AI创业辅导"


def test_chat_router_asks_clarification_for_related_but_vague_question():
    decision = route_chat_message(
        user_message="\u8fd9\u4e2a\u65b9\u5411\u600e\u4e48\u6837\uff1f",
        recent_messages=[],
    )

    assert decision.route == "clarification"
    assert decision.needs_clarification is True
    assert decision.clarifying_question


def test_chat_router_returns_platform_help_for_usage_question():
    decision = route_chat_message(
        user_message="\u4f60\u80fd\u5e2e\u6211\u505a\u4ec0\u4e48\uff1f",
        recent_messages=[],
    )

    assert decision.route == "platform_help"
    assert decision.task_type == "platform_usage"


def test_platform_help_uses_weifeng_persona():
    assert "别有锋魏" in PLATFORM_HELP_QUESTION
    assert "魏锋" in PLATFORM_HELP_QUESTION
    assert "AI 分身" in PLATFORM_HELP_QUESTION


def test_chat_router_blocks_clear_out_of_scope_question():
    decision = route_chat_message(
        user_message="\u8fd9\u53ea\u80a1\u7968\u660e\u5929\u80fd\u4e70\u5417\uff1f",
        recent_messages=[],
    )

    assert decision.route == "boundary_response"
    assert decision.in_scope is False


def test_chat_router_allows_general_non_industry_chat_to_simple_llm():
    decision = route_chat_message(
        user_message="\u6211\u53eb\u5c0f\u8f69",
        recent_messages=[],
    )

    assert decision.route == "general_startup_chat"
    assert decision.task_type == "out_of_scope"
    assert decision.answer_level == "general_chat"


def test_chat_router_routes_emotional_message_to_general_chat_not_industry_clarification():
    decision = route_chat_message(
        user_message="我的爱情没了",
        recent_messages=[],
    )

    assert decision.route == "general_startup_chat"
    assert decision.task_type == "out_of_scope"
    assert decision.in_scope is False
    assert decision.answer_level == "general_chat"
    assert decision.needs_clarification is False
    assert "行业" not in (decision.clarifying_question or "")


def test_chat_router_routes_all_non_industry_questions_to_general_chat():
    examples = [
        "我的爱情没了",
        "帮我简单分析一下这句话是什么意思",
        "今天心情很烦怎么办",
        "帮我写一段周报开头",
        "我想学 Python 应该怎么开始",
        "今天晚上吃什么",
    ]

    for message in examples:
        decision = route_chat_message(user_message=message, recent_messages=[])
        assert decision.route == "general_startup_chat"
        assert decision.in_scope is False
        assert decision.needs_clarification is False


def test_chat_router_allows_creative_request_to_simple_llm():
    decision = route_chat_message(
        user_message="\u5e2e\u6211\u5199\u4e00\u9996\u8bd7",
        recent_messages=[],
    )

    assert decision.route == "general_startup_chat"
    assert decision.in_scope is False


def test_route_after_chat_router_uses_decision_route():
    state = {
        "router_decision": {
            "route": "industry_expert",
            "in_scope": True,
            "task_type": "industry_research",
            "confidence": 0.9,
            "reason": "Concrete industry question.",
        }
    }

    assert route_after_chat_router(state) == "industry_expert"


def test_chat_router_uses_no_thinking_config():
    thinking, effort = LLMGateway._task_reasoning_config("chat_router")

    assert thinking == {"type": "disabled"}
    assert effort is None


def test_chat_agent_prompt_avoids_foreign_model_name_and_prefers_qianwen_or_doubao_examples():
    prompt = load_prompt("chat_agent")
    forbidden = "Chat" + "GPT"

    assert forbidden not in prompt
    assert forbidden.lower() not in prompt.lower()
    assert "千问" in prompt
    assert "豆包" in prompt


def test_chat_agent_prompt_handles_emotional_general_chat_without_business_framework():
    prompt = load_prompt("chat_agent")

    assert "情绪" in prompt
    assert "先接住用户" in prompt
    assert "不要追问行业" in prompt
    assert "所有非行业、非创业、非商业判断的问题" in prompt
    assert "主要擅长行业和创业方向判断" in prompt


def test_general_chat_node_returns_fallback_when_llm_connection_fails(monkeypatch):
    def fake_call_text(self, messages, task_type, **kwargs):
        raise RuntimeError("Connection error.")

    monkeypatch.setattr(chat_graph.LLMGateway, "call_text", fake_call_text)

    state = chat_graph.call_chat_llm_node(
        {
            "user_id": "user_1",
            "conversation_id": "conv_1",
            "user_message": "我今天心情很不好",
            "chat_messages": [],
            "conversation_summary": None,
            "user_profile": {},
            "conversation_context": {},
            "router_decision": {"route": "general_startup_chat"},
            "errors": [],
        }
    )

    assert "模型连接暂时不稳定" in state["assistant_content"]
    assert state["result"]["type"] == "general_startup_chat"
    assert state["result"]["fallback"] is True
    assert state["errors"]


def test_industry_expert_node_returns_fallback_when_subgraph_llm_connection_fails(monkeypatch):
    def fake_run_industry_expert_graph(**kwargs):
        raise RuntimeError("Connection error.")

    monkeypatch.setattr(chat_graph, "run_industry_expert_graph", fake_run_industry_expert_graph)

    state = chat_graph.industry_expert_node(
        {
            "user_id": "user_1",
            "conversation_id": "conv_1",
            "user_message": "AI创业辅导这个方向值得做吗？",
            "router_decision": {
                "in_scope": True,
                "task_type": "industry_research",
                "route": "industry_expert",
                "confidence": 0.95,
                "reason": "industry question",
                "target_subject": "AI创业辅导",
                "user_goal": "判断方向",
            },
            "errors": [],
        }
    )

    assert "模型连接暂时不稳定" in state["assistant_content"]
    assert "AI创业辅导" in state["assistant_content"]
    assert state["result"]["type"] == "industry_expert"
    assert state["result"]["fallback"] is True
    assert state["errors"]


def test_industry_expert_node_passes_answer_level_and_appends_deep_cta(monkeypatch):
    calls = []

    def fake_run_industry_expert_graph(**kwargs):
        calls.append(kwargs)
        return {
            "assistant_content": "AI创业辅导可以看，但先验证真实付费。",
            "markdown": "AI创业辅导可以看，但先验证真实付费。",
            "industry_judgment_id": "judge_1",
            "industry_judgment": {"industry": "AI创业辅导"},
            "qa_result": {"pass": True},
            "industry_understanding": {"target_subject": "AI创业辅导"},
            "analysis_plan": {"target_subject": "AI创业辅导"},
            "result": {"type": "industry_expert", "expert": {"mode": "fast"}},
        }

    monkeypatch.setattr(chat_graph, "run_industry_expert_graph", fake_run_industry_expert_graph)

    state = chat_graph.industry_expert_node(
        {
            "user_id": "user_1",
            "conversation_id": "conv_1",
            "user_message": "AI创业辅导这个方向值得做吗？",
            "router_decision": {
                "in_scope": True,
                "task_type": "industry_research",
                "route": "industry_expert",
                "confidence": 0.95,
                "reason": "industry question",
                "target_subject": "AI创业辅导",
                "user_goal": "判断方向",
                "answer_mode": "standard",
                "answer_level": "industry_brief",
                "should_suggest_deep_analysis": True,
            },
            "errors": [],
        }
    )

    assert calls[0]["answer_level"] == "industry_brief"
    assert calls[0]["force_deep_analysis"] is False
    assert "继续做深度分析" in state["assistant_content"]
    assert state["result"]["answer_level"] == "industry_brief"
