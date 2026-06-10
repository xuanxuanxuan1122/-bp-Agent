from app.agent.skills.bp_project_extractor import extract_project_profile


def test_project_extractor_normalizes_noisy_llm_json(monkeypatch):
    def fake_call_json(self, messages, task_type, **kwargs):
        return {
            "project_name": "Demo",
            "one_liner": ["AI BP 工具"],
            "industry": None,
            "target_customers": "创业者、投资机构",
            "target_users": "创始人",
            "pain_points": None,
            "solution": {"summary": "用 AI 做 BP 诊断"},
            "core_features": "项目画像\n问题诊断\n修改建议",
            "business_model": "订阅收费",
            "competition": "千问；豆包",
            "missing_info": "价格体系、真实案例",
            "source_pages": {
                "project_name": "第1页",
                "business_model": 8,
                "team": ["第12页", "13"],
                "bad": "未提及",
            },
        }

    monkeypatch.setattr("app.agent.skills.bp_project_extractor.LLMGateway.call_json", fake_call_json)

    profile = extract_project_profile(
        [{"page_number": 1, "possible_section": "cover", "text": "项目名称：Demo"}],
        file_name="demo.pdf",
        db=None,
        user_id="user_a",
    )

    assert profile.one_liner == "AI BP 工具"
    assert profile.industry == "未提及"
    assert profile.target_customers == ["创业者", "投资机构"]
    assert profile.target_users == ["创始人"]
    assert profile.solution == "{'summary': '用 AI 做 BP 诊断'}"
    assert profile.core_features == ["项目画像", "问题诊断", "修改建议"]
    assert profile.competition == ["千问", "豆包"]
    assert profile.missing_info == ["价格体系", "真实案例"]
    assert profile.source_pages["project_name"] == [1]
    assert profile.source_pages["business_model"] == [8]
    assert profile.source_pages["team"] == [12, 13]
    assert "bad" not in profile.source_pages
