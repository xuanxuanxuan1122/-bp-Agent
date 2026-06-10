from app.agent.graphs.industry_expert_graph import (
    _answer_mentions_subject,
    _build_lightweight_answer_strategy,
    _build_local_risk_disconfirmation_analysis,
    _enforce_target_subject,
    answer_strategy_node,
    business_model_agent_node,
    customer_agent_node,
    decision_mode_selector_node,
    expert_answer_to_legacy_judgment,
    investor_synthesis_node,
    method_card_selector_node,
    risk_agent_node,
    route_after_qa,
    route_after_understanding,
    understand_question_node,
)
from app.agent.skills import industry_expert as industry_expert_skill
from app.agent.skills.method_cards import select_method_cards
from app.schemas.industry_expert_schema import IndustryExpertAnswer, IndustryOpportunityItem, IndustryRiskItem


def test_local_risk_disconfirmation_uses_dynamic_strategy_not_fixed_twenty_three_recipe():
    analysis = _build_local_risk_disconfirmation_analysis(
        {
            "user_message": "AI 创业辅导这个方向值得做吗？",
            "industry_understanding": {
                "target_subject": "AI 创业辅导",
                "question_type": "direction_judgment",
                "user_focus": [],
                "missing_info": [],
                "assumptions": [],
            },
        }
    )

    joined = "\n".join([*analysis.validation_tests, *analysis.stop_conditions, *analysis.disconfirming_evidence])

    assert "20 个" not in joined
    assert "至少 3 个" not in joined
    assert "千问" in joined or "豆包" in joined
    assert "工作流" in joined or "复用资产" in joined or "数据资产" in joined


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


def test_lightweight_answer_strategy_selects_entry_point_mode():
    strategy = _build_lightweight_answer_strategy(
        "如果我是技术团队，AI 创业辅导适合从哪个切入点开始？",
        industry_expert_skill.IndustryQuestionUnderstanding(
            question_type="entry_point",
            target_subject="AI 创业辅导",
            user_focus=["切入点"],
        ),
    )

    assert strategy.answer_mode == "entry_point"
    assert "早期场景" in strategy.required_angles


def test_lightweight_answer_strategy_routes_market_customer_followup_without_restarting_judgment():
    strategy = _build_lightweight_answer_strategy(
        "那我这个机器的市场怎么样，又有哪些人愿意买单，我该往哪些人身上推荐？",
        industry_expert_skill.IndustryQuestionUnderstanding(
            question_type="market_customer",
            target_subject="智能除草机器人",
            user_focus=["市场", "买单人", "推荐对象"],
        ),
    )

    assert strategy.answer_mode == "entry_point"
    assert strategy.answer_shape == "focused_answer"
    required = "\n".join(strategy.required_angles)
    assert "目标客群分层" in required
    assert "最早买单人" in required
    assert "推荐顺序" in required
    assert "重新判断方向值不值得做" in "\n".join(strategy.skip_angles)


def test_answer_strategy_node_keeps_weifeng_lenses_after_llm_strategy(monkeypatch):
    def weak_llm_strategy(**kwargs):
        return industry_expert_skill.IndustryAnswerStrategy(
            question_type="direction_judgment",
            target_subject="AI 创业辅导",
            user_goal="判断方向是否值得做",
            answer_mode="direction_brief",
            required_angles=["谁付费", "GTM"],
            skip_angles=["反证", "组织/团队匹配"],
            opening_instruction="简短回答。",
        )

    monkeypatch.setattr(industry_expert_skill, "plan_answer_strategy", weak_llm_strategy)

    state = answer_strategy_node(
        {
            "user_id": "test_user",
            "conversation_id": None,
            "user_message": "AI 创业辅导这个方向值得做吗？",
            "industry_understanding": industry_expert_skill.IndustryQuestionUnderstanding(
                question_type="project_idea_judgment",
                target_subject="AI 创业辅导",
            ).model_dump(),
            "analysis_plan": {
                "target_subject": "AI 创业辅导",
                "core_question": "AI 创业辅导这个方向值得做吗？",
            },
            "errors": [],
        }
    )

    strategy = industry_expert_skill.IndustryAnswerStrategy.model_validate(state["answer_strategy"])
    required = "\n".join(strategy.required_angles)
    skipped = "\n".join(strategy.skip_angles)
    assert "投资人初筛" in strategy.opening_instruction
    assert "需求真实性" in required
    assert "第一性原理" in required
    assert "GTM" in required
    assert "Asset for Money" in required
    assert "关键假设" in required
    assert "魏锋判断模式" in strategy.opening_instruction
    assert "不要把这些词当成固定标题" in strategy.opening_instruction
    assert "反证" not in skipped
    assert "组织/团队匹配" not in skipped


def test_answer_strategy_node_keeps_direction_strategy_local(monkeypatch):
    def fail_if_called(**kwargs):
        raise AssertionError("direction_brief strategy should not call LLM planner")

    monkeypatch.setattr(industry_expert_skill, "plan_answer_strategy", fail_if_called)

    state = answer_strategy_node(
        {
            "user_id": "test_user",
            "conversation_id": None,
            "user_message": "AI 创业辅导这个方向值得做吗？",
            "industry_understanding": industry_expert_skill.IndustryQuestionUnderstanding(
                question_type="project_idea_judgment",
                target_subject="AI 创业辅导",
            ).model_dump(),
            "analysis_plan": {
                "target_subject": "AI 创业辅导",
                "core_question": "AI 创业辅导这个方向值得做吗？",
            },
            "errors": [],
        }
    )

    strategy = industry_expert_skill.IndustryAnswerStrategy.model_validate(state["answer_strategy"])
    assert strategy.answer_mode == "direction_brief"
    assert "投资人初筛" in strategy.opening_instruction
    assert state["errors"] == []


def test_decision_mode_selector_routes_risk_question_to_risk_first_nodes():
    state = decision_mode_selector_node(
        {
            "user_message": "AI 创业辅导这个方向最大风险是什么？",
            "question_type": "competition_risk",
            "industry_understanding": industry_expert_skill.IndustryQuestionUnderstanding(
                question_type="competition_risk",
                target_subject="AI 创业辅导",
            ).model_dump(),
            "answer_strategy": industry_expert_skill.IndustryAnswerStrategy(
                target_subject="AI 创业辅导",
                answer_mode="focused_risk",
            ).model_dump(),
        }
    )

    assert state["decision_mode"]["mode"] == "focused_risk"
    assert state["expert_nodes_required"] == ["customer_agent", "risk_agent"]
    assert state["expert_execution_mode"] == "fast"


def test_decision_mode_selector_uses_deep_llm_experts_only_for_deep_screening():
    state = decision_mode_selector_node(
        {
            "user_message": "帮我深度系统分析一下 AI 创业辅导这个方向能不能做",
            "question_type": "project_idea_judgment",
            "industry_understanding": industry_expert_skill.IndustryQuestionUnderstanding(
                question_type="project_idea_judgment",
                target_subject="AI 创业辅导",
            ).model_dump(),
            "answer_strategy": industry_expert_skill.IndustryAnswerStrategy(
                target_subject="AI 创业辅导",
                answer_mode="direction_brief",
                answer_depth="medium",
            ).model_dump(),
        }
    )

    assert state["decision_mode"]["mode"] == "deep_screening"
    assert state["expert_execution_mode"] == "deep"


def test_method_card_selector_outputs_nodes_fields_and_qa_requirements():
    state = method_card_selector_node(
        {
            "user_message": "AI 创业辅导这个方向值得做吗？",
            "question_type": "project_idea_judgment",
            "decision_mode": {"mode": "quick_judgment", "expert_nodes_required": []},
            "answer_strategy": industry_expert_skill.IndustryAnswerStrategy(
                target_subject="AI 创业辅导",
                answer_mode="direction_brief",
            ).model_dump(),
        }
    )

    assert state["expert_nodes_required"] == ["customer_agent", "business_model_agent", "risk_agent"]
    assert "payer" in state["required_output_fields"]
    assert "first_transaction" in state["required_output_fields"]
    assert "fatal_risk" in state["required_output_fields"]
    assert any("谁付钱" in item for item in state["qa_requirements"])


def test_smart_weeding_robot_selects_commercialization_and_hardware_cards():
    selected = select_method_cards(
        answer_mode="direction_brief",
        question_type="direction_judgment",
        user_message="你觉得智能农机特别是智能除草机器人怎么样？",
    )

    assert "customer_demand_card" in selected
    assert "commercialization_card" in selected
    assert "technology_route_card" in selected
    assert "scenario_fit_card" in selected
    assert "channel_service_card" in selected
    assert "bp_diagnosis_card" not in selected


def test_market_buyer_followup_selects_payer_channel_regional_cards_without_restarting():
    state = method_card_selector_node(
        {
            "user_message": "那我这个机器的市场怎么样，又有哪些人愿意买单，我该往哪些人身上推荐？",
            "question_type": "market_customer",
            "decision_mode": {"mode": "quick_judgment", "expert_nodes_required": []},
            "answer_strategy": industry_expert_skill.IndustryAnswerStrategy(
                target_subject="智能除草机器人",
                answer_mode="entry_point",
            ).model_dump(),
        }
    )

    card_names = [card["name"] for card in state["method_cards"]]
    qa = "\n".join(state["qa_requirements"])
    fields = state["required_output_fields"]
    assert "commercialization_card" in card_names
    assert "regional_market_card" in card_names
    assert "channel_service_card" in card_names
    assert "payer_segments" in fields
    assert "channel_owner" in fields
    assert "regional_fit" in fields
    assert "买单人" in qa
    assert "渠道" in qa
    assert "区域" in qa
    assert "bp_diagnosis_card" not in card_names


def test_manufacturing_experience_followup_selects_production_chain_cards():
    selected = select_method_cards(
        answer_mode="entry_point",
        question_type="entry_point",
        user_message="我已经有成熟的农机制造经历，做智能除草机器人还需要注意什么？",
    )

    assert "production_chain_card" in selected
    assert "technology_route_card" in selected
    assert "channel_service_card" in selected
    assert "commercialization_card" in selected


def test_answer_strategy_exposes_investor_brief_shape_for_default_direction_and_deep_modes():
    quick_strategy = _build_lightweight_answer_strategy(
        "AI 创业辅导这个方向值得做吗？",
        industry_expert_skill.IndustryQuestionUnderstanding(
            question_type="project_idea_judgment",
            target_subject="AI 创业辅导",
        ),
    )
    deep_state = decision_mode_selector_node(
        {
            "user_message": "帮我完整系统分析一下 AI 创业辅导这个方向",
            "question_type": "project_idea_judgment",
            "industry_understanding": industry_expert_skill.IndustryQuestionUnderstanding(
                question_type="project_idea_judgment",
                target_subject="AI 创业辅导",
            ).model_dump(),
            "answer_strategy": quick_strategy.model_dump(),
        }
    )

    assert quick_strategy.answer_shape == "investor_brief"
    required = "\n".join(quick_strategy.required_angles)
    assert "产业链/价值链" in required
    assert "回本周期" in required
    assert "渠道/售后" in required
    assert deep_state["decision_mode"]["mode"] == "deep_screening"
    assert deep_state["answer_strategy"]["answer_shape"] == "deep_screening"


def test_core_expert_nodes_create_structured_commercial_judgments():
    base_state = {
        "user_message": "AI 创业辅导这个方向值得做吗？",
        "target_subject": "AI 创业辅导",
        "industry_understanding": industry_expert_skill.IndustryQuestionUnderstanding(
            question_type="project_idea_judgment",
            target_subject="AI 创业辅导",
        ).model_dump(),
        "decision_mode": {"mode": "quick_judgment"},
        "expert_nodes_required": ["customer_agent", "business_model_agent", "risk_agent"],
    }

    state = customer_agent_node(base_state)
    state = business_model_agent_node(state)
    state = risk_agent_node(state)

    assert state["customer_analysis"]["payer"]
    assert state["customer_analysis"]["willingness_to_pay"] in {"proven", "likely", "uncertain", "weak"}
    assert state["business_model_analysis"]["first_transaction"]
    assert state["business_model_analysis"]["assetization_potential"] in {"high", "medium", "low"}
    assert state["risk_disconfirmation_analysis"]["fatal_risk"]
    assert state["risk_disconfirmation_analysis"]["stop_conditions"]


def test_smart_weeding_fast_nodes_create_hardware_agri_specific_judgments():
    base_state = {
        "user_message": "你觉得智能农机特别是智能除草机器人怎么样？",
        "target_subject": "智能除草机器人",
        "industry_understanding": industry_expert_skill.IndustryQuestionUnderstanding(
            question_type="direction_judgment",
            target_subject="智能除草机器人",
        ).model_dump(),
        "decision_mode": {"mode": "quick_judgment"},
        "method_cards": [
            {"name": name}
            for name in select_method_cards(
                answer_mode="direction_brief",
                question_type="direction_judgment",
                user_message="你觉得智能农机特别是智能除草机器人怎么样？",
            )
        ],
        "expert_nodes_required": ["customer_agent", "business_model_agent", "risk_agent"],
    }

    state = customer_agent_node(base_state)
    state = business_model_agent_node(state)
    state = risk_agent_node(state)

    customer_text = " ".join(
        [
            state["customer_analysis"]["user"],
            state["customer_analysis"]["payer"],
            *state["customer_analysis"]["current_alternatives"],
            *state["customer_analysis"]["validation_questions"],
        ]
    )
    business_text = " ".join(
        [
            state["business_model_analysis"]["first_transaction"],
            state["business_model_analysis"]["pricing_model"],
            state["business_model_analysis"]["main_bottleneck"],
        ]
    )
    risk_text = " ".join(
        [
            state["risk_disconfirmation_analysis"]["fatal_risk"],
            *state["risk_disconfirmation_analysis"]["disconfirming_evidence"],
            *state["risk_disconfirmation_analysis"]["stop_conditions"],
            *state["risk_disconfirmation_analysis"]["validation_tests"],
        ]
    )

    assert "合作社" in customer_text or "种植基地" in customer_text
    assert "按亩" in business_text or "租赁" in business_text
    assert "回本" in business_text
    assert "伤苗" in risk_text
    assert "除净率" in risk_text
    assert "售后" in risk_text or "维修" in risk_text


def test_fast_expert_nodes_do_not_call_llm_expert_functions(monkeypatch):
    def fail_if_called(**kwargs):
        raise AssertionError("fast mode should not call LLM expert node")

    monkeypatch.setattr(industry_expert_skill, "analyze_customer_demand", fail_if_called, raising=False)
    state = customer_agent_node(
        {
            "user_id": "test_user",
            "conversation_id": None,
            "user_message": "AI 创业辅导这个方向值得做吗？",
            "target_subject": "AI 创业辅导",
            "expert_execution_mode": "fast",
            "expert_nodes_required": ["customer_agent"],
        }
    )

    assert state["customer_analysis"]["payer"]


def test_deep_expert_node_uses_llm_result_when_enabled(monkeypatch):
    def fake_analyze_customer_demand(**kwargs):
        return industry_expert_skill.CustomerDemandAnalysis(
            customer_clarity="high",
            user="正在融资的早期创始人",
            payer="创始人本人",
            decision_maker="创始人本人",
            pain_strength="high",
            current_alternatives=["线下顾问"],
            why_now="融资窗口前需要更快打磨材料和判断。",
            willingness_to_pay="likely",
            red_flags=[],
            validation_questions=["是否愿意为一次诊断付费？"],
            confidence="high",
        )

    monkeypatch.setattr(industry_expert_skill, "analyze_customer_demand", fake_analyze_customer_demand, raising=False)
    state = customer_agent_node(
        {
            "user_id": "test_user",
            "conversation_id": None,
            "user_message": "帮我深度分析 AI 创业辅导这个方向",
            "target_subject": "AI 创业辅导",
            "expert_execution_mode": "deep",
            "expert_nodes_required": ["customer_agent"],
        }
    )

    assert state["customer_analysis"]["customer_clarity"] == "high"
    assert state["customer_analysis"]["willingness_to_pay"] == "likely"
    assert state["expert_node_sources"]["customer_agent"] == "llm"


def test_investor_synthesis_turns_expert_outputs_into_bet_and_stop_conditions():
    state = {
        "user_message": "AI 创业辅导这个方向值得做吗？",
        "target_subject": "AI 创业辅导",
        "decision_mode": {"mode": "quick_judgment"},
        "customer_analysis": {
            "customer_clarity": "medium",
            "payer": "早期创业者",
            "willingness_to_pay": "uncertain",
            "red_flags": ["愿意问但未必愿意付费"],
            "validation_questions": ["是否愿意为一次具体诊断付费？"],
            "confidence": "medium",
        },
        "business_model_analysis": {
            "first_transaction": "一次具体项目诊断",
            "assetization_potential": "medium",
            "time_for_money_risk": "如果每次都靠人工判断，会退化成咨询生意",
            "asset_for_money_path": "沉淀方法卡、案例库和评估数据",
            "main_bottleneck": "交付成本和可复制性",
            "confidence": "medium",
        },
        "risk_disconfirmation_analysis": {
            "fatal_risk": "用户不愿意为判断付费",
            "risk_level": "high",
            "disconfirming_evidence": ["20 个用户访谈后无人愿意付费"],
            "stop_conditions": ["用户只愿意免费试用"],
            "validation_tests": ["2 周内做 20 个访谈，至少 3 个付费"],
            "recommended_action": "先小额付费测试",
            "confidence": "medium",
        },
    }

    updated = investor_synthesis_node(state)
    synthesis = updated["investor_synthesis"]

    assert synthesis["judgment_level"] == "谨慎关注"
    assert "付费" in synthesis["fatal_risk"]
    assert synthesis["bet_condition"]
    assert synthesis["stop_condition"]
    assert "先小额付费测试" in synthesis["next_action"]
    assert synthesis["action_attitude"] == "小额验证"
    assert synthesis["key_assumption"]
    assert synthesis["disconfirming_signal"]
    assert "先小额付费测试" in synthesis["next_validation_action"]
