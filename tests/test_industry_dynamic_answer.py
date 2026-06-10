from app.agent.graphs import industry_expert_graph
from app.agent.prompt_loader import load_prompt
from app.agent.graphs.industry_expert_graph import (
    _build_lightweight_answer_strategy,
    _render_fallback_dynamic_answer,
    _uses_fixed_report_template,
    _write_dynamic_markdown,
    method_card_selector_node,
)
from app.agent.skills.method_cards import build_method_card_payload, select_method_cards
from app.agent.skills import industry_expert as industry_expert_skill
from app.agent.skills.industry_expert import build_dynamic_industry_answer_messages
from app.schemas.industry_expert_schema import (
    IndustryAnalysisPlan,
    IndustryAnswerStrategy,
    IndustryExpertAnswer,
    IndustryOpportunityAnalysis,
    IndustryOpportunityItem,
    IndustryQuestionUnderstanding,
    IndustryRiskAnalysis,
    IndustryRiskItem,
)


def test_dynamic_answer_prompt_rejects_fixed_twenty_three_validation_recipe():
    prompt = load_prompt("industry_dynamic_answer_writer")

    assert "20 个真实" not in prompt
    assert "找 20" not in prompt
    assert "至少 3 个" not in prompt
    assert "3 个愿意" not in prompt


def _sample_answer() -> IndustryExpertAnswer:
    return IndustryExpertAnswer(
        industry="\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc",
        judgment_level="\u8c28\u614e\u5173\u6ce8",
        confidence="medium",
        one_sentence="\u8fd9\u4e2a\u65b9\u5411\u6709\u673a\u4f1a\uff0c\u4f46\u8981\u4ece\u5177\u4f53\u9ad8\u9891\u573a\u666f\u5207\u5165\u3002",
        reasons=[
            "\u65e9\u671f\u521b\u4e1a\u8005\u9700\u8981\u7ed3\u6784\u5316\u53cd\u9988",
            "\u901a\u7528\u5927\u6a21\u578b\u5df2\u7ecf\u80fd\u89e3\u51b3\u4e00\u90e8\u5206\u6cdb\u95ee\u9898",
        ],
        opportunities=[
            IndustryOpportunityItem(
                point="\u0050\u0042 \u8bca\u65ad\u9ad8\u9891",
                explanation="\u878d\u8d44\u524d\u6750\u6599\u4fee\u6539\u9700\u6c42\u660e\u663e\u3002",
                implication="\u5148\u4ece\u4e00\u6b21\u6027\u8bca\u65ad\u95ed\u73af\u505a\u8d77\u3002",
            )
        ],
        risks=[
            IndustryRiskItem(
                risk="\u4ed8\u8d39\u610f\u613f\u4e0d\u7a33\u5b9a",
                explanation="\u521b\u4e1a\u8005\u65e9\u671f\u9884\u7b97\u6709\u9650\uff0c\u514d\u8d39\u66ff\u4ee3\u65b9\u6848\u5f88\u591a\u3002",
                mitigation="\u5148\u9a8c\u8bc1\u7528\u6237\u662f\u5426\u613f\u610f\u4e3a\u4e00\u6b21\u5177\u4f53\u8bca\u65ad\u4ed8\u8d39\u3002",
            )
        ],
        suitable_team="\u9002\u5408\u61c2\u521b\u4e1a\u5224\u65ad\u548c AI \u4ea7\u54c1\u7684\u56e2\u961f\u3002",
        validation_questions=[
            "\u7528\u6237\u662f\u5426\u613f\u610f\u4e0a\u4f20\u771f\u5b9e BP\uff1f",
            "\u7528\u6237\u662f\u5426\u613f\u610f\u4e3a\u8bca\u65ad\u4ed8\u8d39\uff1f",
        ],
        suggested_entry_point="\u4ece BP \u8bca\u65ad\u548c\u4fee\u6539\u5efa\u8bae\u5207\u5165\u3002",
        final_suggestion="\u5148\u505a\u5c0f\u6837\u672c\u4ed8\u8d39\u9a8c\u8bc1\uff0c\u4e0d\u8981\u6025\u7740\u505a\u5e73\u53f0\u3002",
    )


def test_answer_strategy_focuses_on_risk_question():
    understanding = IndustryQuestionUnderstanding(
        question_type="competition_risk",
        target_subject="\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc",
        user_focus=["\u6700\u5927\u98ce\u9669"],
    )

    strategy = _build_lightweight_answer_strategy(
        "\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u6700\u5927\u98ce\u9669\u662f\u4ec0\u4e48\uff1f",
        understanding,
    )

    assert strategy.answer_mode == "focused_risk"
    assert "\u5b8c\u6574\u673a\u4f1a\u5206\u6790" in strategy.skip_angles


def test_direction_strategy_keeps_weifeng_lenses_without_forcing_report_template():
    strategy = _build_lightweight_answer_strategy(
        "\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f",
        IndustryQuestionUnderstanding(
            question_type="project_idea_judgment",
            target_subject="\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc",
            user_focus=["\u65b9\u5411\u662f\u5426\u503c\u5f97\u505a"],
        ),
    )

    required = "\n".join(strategy.required_angles)
    assert strategy.answer_mode == "direction_brief"
    assert "\u6295\u8d44\u4eba\u521d\u7b5b" in strategy.opening_instruction
    assert "\u9700\u6c42\u771f\u5b9e\u6027" in required
    assert "\u5ba2\u6237\u5230\u5e95\u4e70\u4e0d\u4e70" in required
    assert "\u7b2c\u4e00\u6027\u539f\u7406" in required
    assert "\u0047\u0054\u004d" in required
    assert "\u0041\u0073\u0073\u0065\u0074 \u0066\u006f\u0072 \u004d\u006f\u006e\u0065\u0079" in required
    assert "\u5173\u952e\u5047\u8bbe" in required
    assert "下注条件" in required
    assert "\u9b4f\u950b\u5224\u65ad\u6a21\u5f0f" in strategy.opening_instruction
    assert "\u4e0d\u8981\u628a\u8fd9\u4e9b\u8bcd\u5f53\u6210\u56fa\u5b9a\u6807\u9898" in strategy.opening_instruction
    assert "二次审判" in strategy.opening_instruction
    assert "一句凉话" in strategy.opening_instruction


def test_direction_strategy_selects_core_investor_method_cards():
    strategy = _build_lightweight_answer_strategy(
        "\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f",
        IndustryQuestionUnderstanding(
            question_type="project_idea_judgment",
            target_subject="\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc",
        ),
    )

    assert "customer_demand_card" in strategy.selected_cards
    assert "business_model_card" in strategy.selected_cards
    assert "financial_check_card" in strategy.selected_cards
    assert "risk_uncertainty_card" in strategy.selected_cards
    assert strategy.commercial_judgment_mode == "quick_judgment"


def test_method_card_selector_adds_readable_payload_to_state():
    state = {
        "user_message": "\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f",
        "question_type": "project_idea_judgment",
        "answer_strategy": IndustryAnswerStrategy(
            target_subject="\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc",
            answer_mode="direction_brief",
        ).model_dump(),
    }

    updated = method_card_selector_node(state)

    cards = updated["method_cards"]
    card_names = [card["name"] for card in cards]
    assert "customer_demand_card" in card_names
    assert any("\u8c01\u662f\u4ed8\u6b3e\u4eba" in question for card in cards for question in card["questions"])
    assert updated["answer_strategy"]["selected_cards"] == card_names


def test_method_card_helpers_choose_risk_cards_for_risk_question():
    selected = select_method_cards(
        answer_mode="focused_risk",
        question_type="competition_risk",
        user_message="\u8fd9\u4e2a\u9879\u76ee\u6700\u5927\u98ce\u9669\u662f\u4ec0\u4e48\uff1f",
    )
    payload = build_method_card_payload(selected)

    assert "risk_uncertainty_card" in selected
    assert "weifeng_special_lens_card" in selected
    assert any("\u4ec0\u4e48\u4fe1\u606f\u4f1a\u63a8\u7ffb" in question for card in payload for question in card["questions"])


def test_industry_method_card_selection_does_not_enable_bp_diagnosis_card():
    selected = select_method_cards(
        answer_mode="direction_brief",
        question_type="project_idea_judgment",
        user_message="AI 创业辅导这个方向值得做吗？以后可能会看 BP。",
    )
    payload = build_method_card_payload(selected)

    assert "bp_diagnosis_card" not in selected
    assert all("BP 表达缺口" not in focus for card in payload for focus in card["output_focus"])


def test_direction_fallback_uses_weifeng_lenses_without_template_headings():
    strategy = _build_lightweight_answer_strategy(
        "\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f",
        IndustryQuestionUnderstanding(question_type="project_idea_judgment", target_subject="\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc"),
    )

    markdown = _render_fallback_dynamic_answer(_sample_answer(), strategy)

    assert "\u6211\u7684\u5224\u65ad" in markdown
    assert "\u5ba2\u6237\u5230\u5e95\u4e70\u4e0d\u4e70" in markdown
    assert "\u8fd9\u7b14\u8d26" in markdown
    assert "能站住的地方" not in markdown
    assert "不成立的地方" not in markdown
    assert "验证路径" not in markdown
    assert "谁买单" not in markdown
    assert "凭什么赢" not in markdown
    assert "\u0047\u0054\u004d" in markdown
    assert "\u0041\u0073\u0073\u0065\u0074 \u0066\u006f\u0072 \u004d\u006f\u006e\u0065\u0079" in markdown
    assert "\u5173\u952e\u5047\u8bbe" in markdown
    assert "\u7b2c\u4e00\u6027\u539f\u7406\uff1a" not in markdown
    assert "\u0047\u0054\u004d \u751c\u871c\u70b9\uff1a" not in markdown
    assert "\u0041\u0073\u0073\u0065\u0074 \u0066\u006f\u0072 \u004d\u006f\u006e\u0065\u0079\uff1a" not in markdown
    assert "\u6700\u7ec8\u52a8\u4f5c\uff1a" not in markdown


def test_dynamic_answer_messages_keep_specific_subject_guard():
    strategy = _build_lightweight_answer_strategy(
        "\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f",
        IndustryQuestionUnderstanding(question_type="project_idea_judgment", target_subject="\u0041\u0049\u521b\u4e1a\u8f85\u5bfc"),
    )

    messages = build_dynamic_industry_answer_messages(
        user_message="\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f",
        understanding=IndustryQuestionUnderstanding(target_subject="\u0041\u0049\u521b\u4e1a\u8f85\u5bfc"),
        plan=IndustryAnalysisPlan(
            target_subject="\u0041\u0049\u521b\u4e1a\u8f85\u5bfc",
            core_question="\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f",
        ),
        answer_strategy=strategy,
        opportunity_analysis=IndustryOpportunityAnalysis(),
        risk_analysis=IndustryRiskAnalysis(),
        structured_answer=_sample_answer(),
        method_cards=build_method_card_payload(["customer_demand_card", "business_model_card"]),
    )

    payload = messages[-1]["content"]
    assert "\u0041\u0049\u521b\u4e1a\u8f85\u5bfc" in payload
    assert "\u4e0d\u8981\u6cdb\u5316\u6210" in payload
    assert "\u0041\u0049 \u884c\u4e1a" in payload
    assert "method_cards" in payload
    assert "customer_demand_card" in payload
    assert "\u8c01\u662f\u4ed8\u6b3e\u4eba" in payload


def test_dynamic_answer_messages_include_evidence_summary_when_available():
    strategy = _build_lightweight_answer_strategy(
        "低空经济最近政策怎么样？",
        IndustryQuestionUnderstanding(question_type="industry_judgment", target_subject="低空经济"),
    )

    messages = build_dynamic_industry_answer_messages(
        user_message="低空经济最近政策怎么样？",
        understanding=IndustryQuestionUnderstanding(target_subject="低空经济"),
        plan=IndustryAnalysisPlan(target_subject="低空经济", core_question="低空经济最近政策怎么样？"),
        answer_strategy=strategy,
        opportunity_analysis=IndustryOpportunityAnalysis(),
        risk_analysis=IndustryRiskAnalysis(),
        structured_answer=_sample_answer(),
        evidence_summary={
            "used": True,
            "provider": "deepseek_web_search",
            "summary": "公开资料显示，低空经济近期有政策窗口，但商业化仍需验证。",
        },
    )

    payload = messages[-1]["content"]
    assert "evidence_summary" in payload
    assert "deepseek_web_search" in payload
    assert "公开资料显示" in payload


def test_dynamic_answer_messages_include_recent_context_for_followup_continuity():
    strategy = _build_lightweight_answer_strategy(
        "那我这个机器的市场怎么样，又有哪些人愿意买单，我该往哪些人身上推荐？",
        IndustryQuestionUnderstanding(question_type="market_customer", target_subject="智能除草机器人"),
    )

    messages = build_dynamic_industry_answer_messages(
        user_message="那我这个机器的市场怎么样，又有哪些人愿意买单，我该往哪些人身上推荐？",
        understanding=IndustryQuestionUnderstanding(question_type="market_customer", target_subject="智能除草机器人"),
        plan=IndustryAnalysisPlan(target_subject="智能除草机器人", core_question="市场和买单人分析"),
        answer_strategy=strategy,
        opportunity_analysis=IndustryOpportunityAnalysis(),
        risk_analysis=IndustryRiskAnalysis(),
        structured_answer=_sample_answer(),
        recent_messages=[
            {"role": "user", "content": "你觉得智能农机特别是智能除草机器人怎么样"},
            {"role": "assistant", "content": "智能除草机器人可以看，但不能重注，关键在回本周期和售后。"},
        ],
    )

    payload = messages[-1]["content"]
    assert "recent_messages" in payload
    assert "智能除草机器人可以看，但不能重注" in payload
    assert "这是连续追问" in payload
    assert "不要重复上一轮" in payload


def test_dynamic_writer_receives_new_industry_dimension_method_cards():
    strategy = _build_lightweight_answer_strategy(
        "你觉得智能农机特别是智能除草机器人怎么样？",
        IndustryQuestionUnderstanding(question_type="direction_judgment", target_subject="智能除草机器人"),
    )
    cards = build_method_card_payload(
        [
            "technology_route_card",
            "scenario_fit_card",
            "commercialization_card",
            "production_chain_card",
            "channel_service_card",
            "regional_market_card",
        ]
    )

    messages = build_dynamic_industry_answer_messages(
        user_message="你觉得智能农机特别是智能除草机器人怎么样？",
        understanding=IndustryQuestionUnderstanding(question_type="direction_judgment", target_subject="智能除草机器人"),
        plan=IndustryAnalysisPlan(target_subject="智能除草机器人", core_question="方向判断"),
        answer_strategy=strategy,
        opportunity_analysis=IndustryOpportunityAnalysis(),
        risk_analysis=IndustryRiskAnalysis(),
        structured_answer=_sample_answer(),
        method_cards=cards,
    )

    payload = messages[-1]["content"]
    assert "technology_route_card" in payload
    assert "commercialization_card" in payload
    assert "production_chain_card" in payload
    assert "channel_service_card" in payload
    assert "技术路线" in payload
    assert "回本周期" in payload
    assert "售后" in payload


def test_dynamic_answer_prompt_enforces_weifeng_boss_voice_not_concept_explainer():
    prompt = load_prompt("industry_dynamic_answer_writer")

    assert "二次审判" in prompt
    assert "不要解释概念" in prompt
    assert "下注条件" in prompt
    assert "反证" in prompt
    assert "一句凉话" in prompt
    assert "热闹不是护城河，付费才是" in prompt
    assert "方法卡" in prompt
    assert "先客户后产品" in prompt
    assert "先交易后故事" in prompt
    assert "先现金流后估值" in prompt
    assert "连续追问" in prompt
    assert "不要重复上一轮开场" in prompt


def test_dynamic_answer_prompt_absorbs_report_dimensions_without_fixed_report_shape():
    prompt = load_prompt("industry_dynamic_answer_writer")

    assert "报告维度只作为内部分析变量" in prompt
    assert "技术路线" in prompt
    assert "场景适配" in prompt
    assert "商业化" in prompt
    assert "生产链" in prompt
    assert "渠道和售后" in prompt
    assert "区域市场" in prompt
    assert "不要逐条展开成报告" in prompt
    assert "不要把“能成立的地方”" in prompt
    assert "内部处理标题" in prompt


def test_dynamic_answer_prompt_requires_medium_depth_for_default_direction_judgment():
    prompt = load_prompt("industry_dynamic_answer_writer")

    assert "investor_brief" in prompt
    assert "一两轮对话" in prompt
    assert "1200-1800" in prompt
    assert "一两次询问" in prompt
    assert "产业链" in prompt
    assert "单位经济" in prompt
    assert "回本周期" in prompt
    assert "渠道/售后" in prompt
    assert "自然段落" in prompt
    assert "少用 Markdown 二级标题" in prompt
    assert "给短判断" not in prompt


def test_dynamic_answer_prompt_avoids_foreign_model_name_and_prefers_qianwen_or_doubao_examples():
    prompt = load_prompt("industry_dynamic_answer_writer")
    forbidden = "Chat" + "GPT"

    assert forbidden not in prompt
    assert forbidden.lower() not in prompt.lower()
    assert "千问" in prompt
    assert "豆包" in prompt


def test_dynamic_fallback_answer_does_not_use_full_report_for_risk_question():
    strategy = _build_lightweight_answer_strategy(
        "\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u6700\u5927\u98ce\u9669\u662f\u4ec0\u4e48\uff1f",
        IndustryQuestionUnderstanding(question_type="competition_risk", target_subject="\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc"),
    )

    markdown = _render_fallback_dynamic_answer(_sample_answer(), strategy)

    assert "\u6700\u5927\u98ce\u9669" in markdown
    assert "\u4e00\u53e5\u8bdd\u7ed3\u8bba" not in markdown
    assert "\u9002\u5408\u4ec0\u4e48\u56e2\u961f" not in markdown


def test_dynamic_fallback_answer_focuses_business_model_question():
    strategy = _build_lightweight_answer_strategy(
        "\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc\u5546\u4e1a\u6a21\u5f0f\u600e\u4e48\u8bbe\u8ba1\uff1f",
        IndustryQuestionUnderstanding(question_type="business_model", target_subject="\u0041\u0049 \u521b\u4e1a\u8f85\u5bfc"),
    )

    markdown = _render_fallback_dynamic_answer(_sample_answer(), strategy)

    assert "\u5546\u4e1a\u6a21\u5f0f" in markdown
    assert "\u8c01\u4ed8\u8d39" in markdown
    assert "\u4e3b\u8981\u673a\u4f1a\u70b9" not in markdown


def test_fixed_report_template_detector_catches_old_headings():
    markdown = """# 初步判断：AI创业辅导

## 一句话结论
这是一个方向判断。

## 判断等级
- 判断：谨慎关注

## 主要机会点
1. 有需求
"""

    assert _uses_fixed_report_template(markdown)


def test_fixed_report_template_detector_catches_internal_method_headings():
    markdown = """这个方向可以看，但不能重注。

**能成立的地方**

痛点够痛。

**不成立的地方**

客户可能不买单。

**谁买单、为什么现在买单**

大型客户愿意算账。

**凭什么赢**

靠数据和渠道。
"""

    assert _uses_fixed_report_template(markdown)


def test_dynamic_writer_rejects_old_fixed_report_template(monkeypatch):
    def fake_dynamic_answer(**kwargs):
        return """# 初步判断：AI创业辅导

## 一句话结论
这个方向可以看。

## 判断等级
- 判断：谨慎关注

## 主要机会点
1. 有需求
"""

    monkeypatch.setattr(industry_expert_skill, "write_dynamic_industry_answer", fake_dynamic_answer)

    state = {
        "user_id": "user_1",
        "conversation_id": None,
        "user_message": "AI创业辅导这个方向值得做吗？",
        "industry_understanding": IndustryQuestionUnderstanding(
            target_subject="AI创业辅导",
        ).model_dump(),
        "analysis_plan": IndustryAnalysisPlan(
            target_subject="AI创业辅导",
            core_question="AI创业辅导这个方向值得做吗？",
        ).model_dump(),
        "opportunity_analysis": IndustryOpportunityAnalysis().model_dump(),
        "risk_analysis": IndustryRiskAnalysis().model_dump(),
        "errors": [],
    }
    strategy = IndustryAnswerStrategy(target_subject="AI创业辅导", answer_mode="direction_brief")

    markdown = _write_dynamic_markdown(state, _sample_answer(), strategy)

    assert not _uses_fixed_report_template(markdown)
    assert "## 一句话结论" not in markdown
    assert "## 判断等级" not in markdown
