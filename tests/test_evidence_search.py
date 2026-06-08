from app.agent.graphs.industry_expert_graph import evidence_search_node
from app.agent.skills.evidence_search import build_evidence_search_query, should_use_evidence_search


def test_should_use_evidence_search_for_policy_competitor_and_financing_questions():
    assert should_use_evidence_search("低空经济最近政策怎么样？")
    assert should_use_evidence_search("农业机器人有哪些竞品？")
    assert should_use_evidence_search("企业 AI 培训最近融资情况如何？")


def test_should_not_use_evidence_search_for_plain_direction_judgment():
    assert not should_use_evidence_search("AI创业辅导这个方向值得做吗？")
    assert not should_use_evidence_search("这个项目最大风险是什么？")


def test_build_evidence_search_query_uses_specific_subject_and_user_focus():
    query = build_evidence_search_query(
        user_message="低空经济最近政策怎么样？",
        target_subject="低空经济",
        question_type="industry_judgment",
    )

    assert "低空经济" in query
    assert "政策" in query
    assert "公开资料" in query


def test_evidence_search_node_attaches_deepseek_summary(monkeypatch):
    calls = []

    def fake_search_web_summary(self, query, **kwargs):
        calls.append({"query": query, **kwargs})
        return {
            "used": True,
            "provider": "deepseek_web_search",
            "summary": "公开资料显示，低空经济近期有政策窗口，但商业化仍需验证。",
            "query": query,
        }

    monkeypatch.setattr("app.agent.graphs.industry_expert_graph.LLMGateway.search_web_summary", fake_search_web_summary)

    state = evidence_search_node(
        {
            "user_id": "user_1",
            "conversation_id": "conv_1",
            "user_message": "低空经济最近政策怎么样？",
            "question_type": "industry_judgment",
            "target_subject": "低空经济",
            "industry_understanding": {"target_subject": "低空经济", "question_type": "industry_judgment"},
            "errors": [],
        }
    )

    assert calls
    assert state["evidence_summary"]["used"] is True
    assert "低空经济" in state["evidence_summary"]["summary"]


def test_evidence_search_node_skips_plain_judgment(monkeypatch):
    def fail_if_called(self, query, **kwargs):
        raise AssertionError("plain direction judgment should not trigger web search")

    monkeypatch.setattr("app.agent.graphs.industry_expert_graph.LLMGateway.search_web_summary", fail_if_called)

    state = evidence_search_node(
        {
            "user_id": "user_1",
            "conversation_id": "conv_1",
            "user_message": "AI创业辅导这个方向值得做吗？",
            "question_type": "industry_judgment",
            "target_subject": "AI创业辅导",
            "industry_understanding": {"target_subject": "AI创业辅导", "question_type": "industry_judgment"},
            "errors": [],
        }
    )

    assert state["evidence_summary"]["used"] is False
