from app.agent.graphs.industry_expert_graph import (
    _answer_mentions_subject,
    _enforce_target_subject,
    expert_answer_to_legacy_judgment,
    route_after_qa,
    route_after_understanding,
    understand_question_node,
)
from app.agent.skills import industry_expert as industry_expert_skill
from app.schemas.industry_expert_schema import IndustryExpertAnswer, IndustryOpportunityItem, IndustryRiskItem


def test_route_after_understanding_asks_only_when_target_missing():
    state = {
        "industry_understanding": {
            "question_type": "industry_judgment",
            "target_subject": "未明确",
            "user_focus": [],
            "missing_info": ["行业对象"],
            "assumptions": [],
            "should_ask_clarifying": True,
            "clarifying_question": "你想判断哪个行业？",
        }
    }

    assert route_after_understanding(state) == "ask_clarifying"


def test_route_after_understanding_continues_when_subject_exists():
    state = {
        "industry_understanding": {
            "question_type": "industry_judgment",
            "target_subject": "AI 创业辅导",
            "user_focus": ["是否值得做"],
            "missing_info": ["目标客户"],
            "assumptions": ["先做早期创业者"],
            "should_ask_clarifying": True,
            "clarifying_question": "你优先服务谁？",
        }
    }

    assert route_after_understanding(state) == "plan_analysis"


def test_route_after_qa_rewrites_once_when_needed():
    state = {
        "qa_result": {
            "pass": False,
            "issues": ["回答过度承诺"],
            "need_rewrite": True,
            "rewrite_instruction": "删除确定性融资承诺。",
        }
    }

    assert route_after_qa(state) == "rewrite_answer"


def test_expert_answer_maps_to_legacy_industry_judgment():
    answer = IndustryExpertAnswer(
        industry="AI 创业辅导",
        judgment_level="值得关注",
        confidence="medium",
        one_sentence="可以看，但要从 BP 诊断这类高频场景切入。",
        reasons=["早期创业者需要结构化反馈"],
        opportunities=[IndustryOpportunityItem(point="高频材料修改", explanation="BP 和项目表达反复出现。")],
        risks=[IndustryRiskItem(risk="付费意愿不稳定", explanation="创业者预算有限。")],
        suitable_team="适合懂创业判断和 AI 产品的团队。",
        validation_questions=["创业者是否愿意付费？"],
        suggested_entry_point="上传 BP 后生成诊断和修改建议。",
        final_suggestion="先测试真实付费意愿。",
    )

    legacy = expert_answer_to_legacy_judgment(answer)

    assert legacy.industry == "AI 创业辅导"
    assert legacy.opportunities[0].point == "高频材料修改"
    assert legacy.risks[0].risk == "付费意愿不稳定"


def test_subject_hint_overrides_overly_broad_model_subject(monkeypatch):
    def fake_understand_industry_question(**kwargs):
        return {
            "question_type": "industry_judgment",
            "target_subject": "AI行业整体",
            "user_focus": ["是否值得做"],
            "missing_info": [],
            "assumptions": [],
            "should_ask_clarifying": False,
            "clarifying_question": "",
        }

    monkeypatch.setattr(
        industry_expert_skill,
        "understand_industry_question",
        lambda **kwargs: industry_expert_skill.IndustryQuestionUnderstanding.model_validate(
            fake_understand_industry_question(**kwargs)
        ),
    )

    state = understand_question_node(
        {
            "user_id": "test_user",
            "conversation_id": None,
            "user_message": "AI创业辅导这个方向值得做吗？",
            "subject_hint": "AI创业辅导",
            "chat_messages": [],
            "errors": [],
        }
    )

    assert state["target_subject"] == "AI创业辅导"


def test_local_subject_guard_requires_body_to_match_specific_subject():
    answer = IndustryExpertAnswer(
        industry="AI",
        judgment_level="谨慎关注",
        confidence="medium",
        one_sentence="AI行业整体机会大，但竞争激烈。",
        reasons=["企业端需求真实"],
        opportunities=[IndustryOpportunityItem(point="垂直应用", explanation="医疗、金融等领域有机会。")],
        risks=[IndustryRiskItem(risk="竞争激烈", explanation="巨头占据平台层。")],
        suitable_team="适合强技术团队。",
        validation_questions=["是否有明确付费客户？"],
        suggested_entry_point="从垂直应用切入。",
        final_suggestion="谨慎验证。",
    )

    fixed = _enforce_target_subject({"target_subject": "AI创业辅导"}, answer)

    assert fixed.industry == "AI创业辅导"
    assert not _answer_mentions_subject(fixed, "AI创业辅导")
