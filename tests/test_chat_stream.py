from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.schemas.industry_expert_schema import IndustryExpertAnswer
from app.storage.database import Base, get_db
from app.storage.models import Message


def _client_with_memory_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    client.testing_engine = engine
    client.testing_session_local = testing_session_local
    return client


def test_general_chat_stream_uses_deepseek_stream_text(monkeypatch):
    client = _client_with_memory_db()
    stream_calls = []

    def fake_stream_text(self, messages, task_type, **kwargs):
        stream_calls.append({"task_type": task_type, "messages": messages})
        yield "你好，"
        yield "小轩。"

    monkeypatch.setattr("app.services.chat_agent_service.LLMGateway.stream_text", fake_stream_text)

    try:
        created = client.post(
            "/api/conversations",
            json={"title": "stream chat"},
            headers={"X-User-Id": "stream_user"},
        )
        conversation_id = created.json()["id"]

        response = client.post(
            f"/api/conversations/{conversation_id}/chat/stream",
            json={"content": "你好我叫小轩"},
            headers={"X-User-Id": "stream_user"},
        )

        assert response.status_code == 200
        body = response.text
        assert stream_calls
        assert stream_calls[0]["task_type"] == "chat_agent"
        assert body.count("event: llm_chunk") == 2
        assert "你好，" in body
        assert "小轩。" in body

        with client.testing_session_local() as db:
            messages = db.query(Message).filter(Message.conversation_id == conversation_id).all()
            assert [message.role for message in messages] == ["user", "assistant"]
            assert messages[-1].content == "你好，小轩。"
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=client.testing_engine)


def test_unmatched_general_chat_stream_routes_to_simple_chat(monkeypatch):
    client = _client_with_memory_db()
    stream_calls = []

    def fake_stream_text(self, messages, task_type, **kwargs):
        stream_calls.append({"task_type": task_type, "messages": messages})
        yield "可以先吃点清淡的，"
        yield "别空着肚子硬扛。"

    monkeypatch.setattr("app.services.chat_agent_service.LLMGateway.stream_text", fake_stream_text)

    try:
        created = client.post(
            "/api/conversations",
            json={"title": "stream general chat"},
            headers={"X-User-Id": "stream_user"},
        )
        conversation_id = created.json()["id"]

        response = client.post(
            f"/api/conversations/{conversation_id}/chat/stream",
            json={"content": "今天晚上吃什么"},
            headers={"X-User-Id": "stream_user"},
        )

        assert response.status_code == 200
        body = response.text
        assert "event: error" not in body
        assert stream_calls
        assert stream_calls[0]["task_type"] == "chat_agent"
        assert "可以先吃点清淡的，" in body

        with client.testing_session_local() as db:
            messages = db.query(Message).filter(Message.conversation_id == conversation_id).all()
            assert [message.role for message in messages] == ["user", "assistant"]
            assert messages[-1].content == "可以先吃点清淡的，别空着肚子硬扛。"
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=client.testing_engine)


def test_industry_chat_stream_uses_deepseek_stream_for_final_answer(monkeypatch):
    import app.services.chat_agent_service as chat_agent_service

    client = _client_with_memory_db()
    stream_calls = []
    evidence_calls = []

    def fake_route_chat_node(state):
        return {
            **state,
            "router_decision": {
                "in_scope": True,
                "task_type": "industry_research",
                "route": "industry_expert",
                "confidence": 0.95,
                "reason": "industry question",
                "target_subject": "AI 创业辅导",
                "user_goal": "判断方向",
                "needs_clarification": False,
                "clarifying_question": "",
                "answer_mode": "standard",
                "answer_level": "industry_brief",
                "should_suggest_deep_analysis": True,
                "deep_analysis_reason": "可继续补公开资料做深度分析。",
                "risk_level": "normal",
            },
        }

    def fake_load_recent_context_node(state):
        return {**state, "chat_messages": [], "errors": state.get("errors", [])}

    def fake_understand_question_node(state):
        return {
            **state,
            "question_type": "industry_judgment",
            "target_subject": "AI 创业辅导",
            "user_focus": ["是否值得做"],
            "missing_info": [],
            "assumptions": [],
            "industry_understanding": {
                "question_type": "industry_judgment",
                "target_subject": "AI 创业辅导",
                "user_focus": ["是否值得做"],
                "missing_info": [],
                "assumptions": [],
                "should_ask_clarifying": False,
                "clarifying_question": "",
            },
        }

    def fake_plan_analysis_node(state):
        return {
            **state,
            "analysis_plan": {
                "target_subject": "AI 创业辅导",
                "core_question": state["user_message"],
                "analysis_dimensions": ["付费方"],
                "assumptions": [],
                "output_focus": ["判断"],
            },
        }

    def fake_answer_strategy_node(state):
        return {
            **state,
            "answer_strategy": {
                "question_type": "industry_judgment",
                "target_subject": "AI 创业辅导",
                "user_goal": "判断方向",
                "answer_mode": "direction_brief",
                "answer_depth": "medium",
                "required_angles": ["谁付费"],
                "skip_angles": [],
                "answer_style": "direct",
                "should_use_full_report": False,
                "opening_instruction": "",
            },
        }

    def fake_opportunity_analysis_node(state):
        return {
            **state,
            "opportunity_notes": [],
            "opportunity_analysis": {
                "opportunities": [],
                "suggested_entry_points": [],
                "early_validation_signals": [],
            },
        }

    def fake_risk_analysis_node(state):
        return {
            **state,
            "risk_notes": [],
            "risk_analysis": {
                "risks": [],
                "red_flags": [],
                "uncertainty_notes": [],
            },
        }

    def fake_evidence_search_node(state):
        evidence_calls.append(state["user_message"])
        return {
            **state,
            "evidence_summary": {
                "used": True,
                "provider": "deepseek_web_search",
                "summary": "公开资料显示，AI 创业辅导相关工具需要验证付费意愿。",
            },
        }

    def fake_write_answer(state, rewrite_instruction=None):
        return IndustryExpertAnswer(
            industry="AI 创业辅导",
            judgment_level="谨慎关注",
            confidence="medium",
            one_sentence="AI 创业辅导可以看，但先验证付费。",
            reasons=["需求存在，但付费不清晰。"],
            opportunities=[],
            risks=[],
            suitable_team="懂创业判断和 AI 产品的团队。",
            validation_questions=["谁付费？"],
            suggested_entry_point="先做 BP 诊断。",
            final_suggestion="小额试错：先验证真实付费。",
            disclaimer="这是基于当前信息的判断，不构成投资建议。",
        )

    def fake_qa_guard_node(state):
        return {**state, "qa_result": {"pass": True, "issues": [], "need_rewrite": False, "rewrite_instruction": ""}}

    def fake_save_judgment_node(state):
        return {
            **state,
            "industry_judgment_id": "judge_1",
            "industry_judgment": {"industry": "AI 创业辅导"},
            "result": {"type": "industry_expert", "judgment_id": "judge_1"},
        }

    def fake_stream_text(self, messages, task_type, **kwargs):
        stream_calls.append({"task_type": task_type, "messages": messages})
        yield "AI 创业辅导"
        yield "要先验证谁付费。"

    monkeypatch.setattr(chat_agent_service.chat_graph, "route_chat_node", fake_route_chat_node)
    monkeypatch.setattr(chat_agent_service.industry_graph, "load_recent_context_node", fake_load_recent_context_node)
    monkeypatch.setattr(chat_agent_service.industry_graph, "understand_question_node", fake_understand_question_node)
    monkeypatch.setattr(chat_agent_service.industry_graph, "route_after_understanding", lambda state: "plan_analysis")
    monkeypatch.setattr(chat_agent_service.industry_graph, "plan_analysis_node", fake_plan_analysis_node)
    monkeypatch.setattr(chat_agent_service.industry_graph, "answer_strategy_node", fake_answer_strategy_node)
    monkeypatch.setattr(chat_agent_service.industry_graph, "opportunity_analysis_node", fake_opportunity_analysis_node)
    monkeypatch.setattr(chat_agent_service.industry_graph, "risk_analysis_node", fake_risk_analysis_node)
    monkeypatch.setattr(chat_agent_service.industry_graph, "evidence_search_node", fake_evidence_search_node)
    monkeypatch.setattr(chat_agent_service.industry_graph, "_write_answer", fake_write_answer)
    monkeypatch.setattr(chat_agent_service.industry_graph, "_enforce_target_subject", lambda state, answer: answer)
    monkeypatch.setattr(chat_agent_service.industry_graph, "qa_guard_node", fake_qa_guard_node)
    monkeypatch.setattr(chat_agent_service.industry_graph, "route_after_qa", lambda state: "save_judgment")
    monkeypatch.setattr(chat_agent_service.industry_graph, "save_judgment_node", fake_save_judgment_node)
    monkeypatch.setattr("app.services.chat_agent_service.LLMGateway.stream_text", fake_stream_text)

    try:
        created = client.post(
            "/api/conversations",
            json={"title": "industry stream chat"},
            headers={"X-User-Id": "stream_user"},
        )
        conversation_id = created.json()["id"]

        response = client.post(
            f"/api/conversations/{conversation_id}/chat/stream",
            json={"content": "AI 创业辅导这个方向值得做吗？"},
            headers={"X-User-Id": "stream_user"},
        )

        assert response.status_code == 200
        body = response.text
        assert evidence_calls == ["AI 创业辅导这个方向值得做吗？"]
        assert stream_calls
        assert stream_calls[0]["task_type"] == "industry_dynamic_answer_writer"
        assert "evidence_summary" in stream_calls[0]["messages"][-1]["content"]
        assert "deepseek_web_search" in stream_calls[0]["messages"][-1]["content"]
        assert body.count("event: llm_chunk") > 2
        assert "AI 创业辅导" in body
        assert "要先验证谁付费。" in body
        assert "继续做深度分析" in body

        with client.testing_session_local() as db:
            messages = db.query(Message).filter(Message.conversation_id == conversation_id).all()
            assert "AI 创业辅导要先验证谁付费。" in messages[-1].content
            assert "继续做深度分析" in messages[-1].content
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=client.testing_engine)
