from __future__ import annotations

from functools import lru_cache
from typing import Literal

from langgraph.graph import END, START, StateGraph
from sqlalchemy import desc

from app.agent.checkpoint import get_langgraph_checkpointer
from app.agent.skills.evidence_search import build_evidence_search_query, should_use_evidence_search
from app.agent.skills import industry_expert as industry_expert_skill
from app.agent.skills.disconfirmation_strategy import build_dynamic_disconfirmation_strategy
from app.agent.skills.method_cards import build_method_card_payload, select_method_cards
from app.agent.state import AgentState
from app.core.config import get_settings
from app.llm.llm_gateway import LLMGateway
from app.observability import get_tracer
from app.schemas.industry_expert_schema import (
    BusinessModelAnalysis,
    CustomerDemandAnalysis,
    DecisionModeSelection,
    IndustryAnalysisPlan,
    IndustryAnswerStrategy,
    IndustryExpertAnswer,
    IndustryExpertQA,
    IndustryOpportunityAnalysis,
    IndustryQuestionUnderstanding,
    IndustryRiskAnalysis,
    InvestorSynthesis,
    RiskDisconfirmationAnalysis,
)
from app.schemas.project_schema import ProjectProfile
from app.schemas.industry_schema import IndustryJudgment, Opportunity, Risk
from app.storage.database import SessionLocal
from app.storage.models import Conversation, IndustryJudgment as IndustryJudgmentModel, Message


FIXED_REPORT_TEMPLATE_MARKERS = (
    "# 初步判断",
    "## 一句话结论",
    "## 判断等级",
    "## 为什么这么判断",
    "## 主要机会点",
    "## 主要风险点",
    "## 适合什么团队",
    "## 最应该验证",
    "## 建议切入点",
    "## 结论",
)

INTERNAL_METHOD_TITLE_MARKERS = (
    "**能成立的地方**",
    "**不成立的地方**",
    "**谁买单、为什么现在买单**",
    "**这笔账能不能跑通**",
    "**凭什么赢**",
    "**什么信号会推翻判断**",
    "**现在最值得做的验证**",
    "**验证路径**",
    "## 能成立的地方",
    "## 不成立的地方",
    "## 谁买单、为什么现在买单",
    "## 这笔账能不能跑通",
    "## 凭什么赢",
    "## 什么信号会推翻判断",
    "## 现在最值得做的验证",
    "## 验证路径",
)


def load_recent_context_node(state: AgentState) -> AgentState:
    if not state.get("conversation_id"):
        return {**state, "chat_messages": [], "errors": state.get("errors", [])}

    with SessionLocal() as db:
        conversation = db.get(Conversation, state["conversation_id"])
        if conversation is None or conversation.user_id != state["user_id"]:
            raise ValueError("Conversation not found.")
        conversation.status = "industry_judging"
        messages = (
            db.query(Message)
            .filter(Message.conversation_id == conversation.id, Message.user_id == state["user_id"])
            .order_by(desc(Message.created_at))
            .limit(12)
            .all()
        )
        db.commit()
        recent_messages = [
            {"role": message.role, "content": message.content or ""}
            for message in reversed(messages)
            if message.role in {"user", "assistant"}
        ]
        return {**state, "chat_messages": recent_messages, "errors": state.get("errors", [])}


def understand_question_node(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        understanding = industry_expert_skill.understand_industry_question(
            user_message=state["user_message"],
            recent_messages=state.get("chat_messages", []),
            db=db,
            user_id=state["user_id"],
            conversation_id=state.get("conversation_id"),
        )
    subject_hint = (state.get("subject_hint") or "").strip()
    if subject_hint and subject_hint not in {"未明确", state["user_message"]}:
        understanding = understanding.model_copy(
            update={
                "target_subject": subject_hint,
                "should_ask_clarifying": False,
                "clarifying_question": "",
            }
        )
    return {
        **state,
        "question_type": understanding.question_type,
        "target_subject": understanding.target_subject,
        "user_focus": understanding.user_focus,
        "missing_info": understanding.missing_info,
        "assumptions": understanding.assumptions,
        "industry_understanding": understanding.model_dump(),
    }


def ask_clarifying_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    content = understanding.clarifying_question or "你想判断的是哪个行业、赛道或创业方向？"
    _set_conversation_status(state, "asking_missing_info")
    return {
        **state,
        "assistant_content": content,
        "markdown": content,
        "result": {
            "type": "industry_clarification",
            "understanding": understanding.model_dump(),
        },
    }


def plan_analysis_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    plan = _build_lightweight_plan(state["user_message"], understanding)
    return {**state, "analysis_plan": plan.model_dump()}


def answer_strategy_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    strategy = _build_lightweight_answer_strategy(state["user_message"], understanding)
    if strategy.answer_mode == "direction_brief":
        strategy = _enforce_investor_screening_strategy(strategy)
    return {**state, "answer_strategy": strategy.model_dump()}


def decision_mode_selector_node(state: AgentState) -> AgentState:
    strategy = IndustryAnswerStrategy.model_validate(state["answer_strategy"])
    text = state["user_message"].strip()
    mode = "quick_judgment"
    nodes = ["customer_agent", "business_model_agent", "risk_agent"]
    reason = "用户在判断一个商业/创业方向，先跑客户、交易和反证三类核心判断。"
    answer_depth = strategy.answer_depth

    if strategy.answer_mode == "focused_risk":
        mode = "focused_risk"
        nodes = ["customer_agent", "risk_agent"]
        reason = "用户聚焦最大风险，优先跑风险反证节点，并补一层客户/付款人判断避免风险泛化。"
    elif strategy.answer_mode == "business_model":
        mode = "business_model_review"
        nodes = ["customer_agent", "business_model_agent", "risk_agent"]
        reason = "用户关心商业模式，需要先判断付款人、第一笔交易和反证条件。"
    elif strategy.answer_mode == "validation_plan":
        mode = "focused_risk"
        nodes = ["risk_agent"]
        reason = "用户关心验证动作，优先找关键假设和停止条件。"
    elif strategy.answer_mode in {"entry_point", "comparison"}:
        mode = "quick_judgment"
        nodes = ["customer_agent", "business_model_agent", "risk_agent"]
        reason = "用户需要选择或切入建议，需要保留客户、交易和风险三个判断。"

    force_deep_analysis = bool(state.get("force_deep_analysis") or state.get("answer_level") == "industry_deep")
    if force_deep_analysis or any(keyword in text for keyword in ["完整", "全面", "深度", "详细判断", "系统分析"]):
        mode = "deep_screening"
        nodes = ["customer_agent", "business_model_agent", "risk_agent"]
        reason = "用户要求更完整判断，当前 MVP 先跑三类核心专家节点。"
        answer_depth = "deep"

    evidence_mode = "need_web_or_database" if force_deep_analysis or should_use_evidence_search(text) else "user_context_only"
    expert_execution_mode = _resolve_expert_execution_mode(mode)
    answer_shape = _answer_shape_for_decision(
        mode=mode,
        answer_depth=answer_depth,
        answer_mode=strategy.answer_mode,
    )
    strategy = strategy.model_copy(update={"answer_depth": answer_depth, "answer_shape": answer_shape})
    decision = DecisionModeSelection(
        mode=mode,
        reason=reason,
        expert_nodes_required=nodes,
        expert_execution_mode=expert_execution_mode,
        evidence_mode=evidence_mode,
        answer_depth=answer_depth,
    )
    return {
        **state,
        "decision_mode": decision.model_dump(),
        "answer_strategy": strategy.model_dump(),
        "expert_execution_mode": expert_execution_mode,
        "expert_nodes_required": nodes,
        "expert_nodes_used": [],
        "expert_node_sources": {},
    }


def method_card_selector_node(state: AgentState) -> AgentState:
    strategy = IndustryAnswerStrategy.model_validate(state["answer_strategy"])
    selected_cards = strategy.selected_cards or select_method_cards(
        answer_mode=strategy.answer_mode,
        question_type=strategy.question_type or state.get("question_type") or "",
        user_message=state["user_message"],
    )
    method_cards = build_method_card_payload(selected_cards)
    decision = DecisionModeSelection.model_validate(state.get("decision_mode") or {})
    expert_nodes_required = decision.expert_nodes_required or _required_nodes_from_cards(selected_cards)
    required_output_fields, qa_requirements = _method_contract_from_cards(selected_cards)
    strategy = strategy.model_copy(
        update={
            "selected_cards": [card["name"] for card in method_cards],
            "commercial_judgment_mode": _commercial_judgment_mode_for_strategy(strategy),
        }
    )
    return {
        **state,
        "answer_strategy": strategy.model_dump(),
        "method_cards": method_cards,
        "expert_nodes_required": expert_nodes_required,
        "required_output_fields": required_output_fields,
        "qa_requirements": qa_requirements,
    }


def _enforce_investor_screening_strategy(strategy: IndustryAnswerStrategy) -> IndustryAnswerStrategy:
    if strategy.answer_mode != "direction_brief":
        return strategy

    required_defaults = [
        "投资人初筛：先给判断，但只挑最能决定成败的 4-6 个关键假设展开",
        "魏锋判断模式：作为内部判断语言使用，不要把这些词当成固定标题",
        "第一性原理：这件事到底解决什么问题，谁付费，为什么现在愿意付费",
        "GTM 甜蜜点：需求是否已被教育、痛点是否清晰、竞争格局是否尚未固化",
        "Asset for Money：能否沉淀技术、数据、渠道、品牌、客户关系或组织能力",
        "真机会：行业趋势、需求真实性、市场空间里哪个变量最关键",
        "客户到底买不买：目标客户、痛点强度、付费意愿和替代方案是否成立",
        "商业可行性：商业模式、单位经济、增长路径是否跑得通",
        "产业链/价值链：这个具体行业的钱、货、服务和决策权分别卡在哪一环",
        "回本周期：客户买单前要算清一次性投入、运营维护、替代人工或替代方案后的回收时间",
        "渠道/售后：硬件、农业、ToB 等方向必须判断渠道、交付、维修、备件和服务网络会不会拖垮规模化",
        "凭什么赢：竞争格局、产品能力、壁垒、团队匹配里最关键的一项",
        "关键假设/反证：什么信息会推翻当前判断",
        "下注条件：什么证据出现才值得继续投时间、钱和团队",
        "下一步动作：观察、小额试错、继续尽调、回避或信息不足暂不判断",
    ]
    required = [*strategy.required_angles]
    for angle in required_defaults:
        if not any(angle.split("：", 1)[0] in existing for existing in required):
            required.append(angle)

    forbidden_skip_keywords = ("反证", "组织/团队匹配", "团队", "关键假设", "下一步动作")
    skip_angles = [
        angle
        for angle in strategy.skip_angles
        if not any(keyword in angle for keyword in forbidden_skip_keywords)
    ]
    instruction = strategy.opening_instruction or ""
    if "投资人初筛" not in instruction:
        instruction = (
            f"{instruction} 使用投资人初筛框架作为内部思考：不要逐项展开 12 个维度，"
            "先判断这是不是一个真机会，再挑客户是否购买、商业可行性、凭什么赢、"
            "关键假设/反证、下注条件和下一步动作中最相关的 4-6 个点回答。"
            "保留魏锋判断模式、第一性原理、GTM 甜蜜点、Asset for Money 这些判断理念，"
            "但不要把这些词当成固定标题或每次必讲的模板。"
            "回答要像老板视角的二次审判，可以用一句凉话收束，但不要鸡汤。"
        ).strip()
    return strategy.model_copy(
        update={
            "required_angles": required,
            "skip_angles": skip_angles,
            "opening_instruction": instruction,
        }
    )


def _strategy_with_method_cards(strategy: IndustryAnswerStrategy, user_message: str) -> IndustryAnswerStrategy:
    selected_cards = strategy.selected_cards or select_method_cards(
        answer_mode=strategy.answer_mode,
        question_type=strategy.question_type,
        user_message=user_message,
    )
    return strategy.model_copy(
        update={
            "selected_cards": selected_cards,
            "commercial_judgment_mode": _commercial_judgment_mode_for_strategy(strategy),
        }
    )


def _commercial_judgment_mode_for_strategy(strategy: IndustryAnswerStrategy) -> str:
    if strategy.answer_mode in {"focused_risk", "validation_plan"}:
        return "risk_first"
    if strategy.answer_mode == "business_model":
        return "transaction_first"
    if strategy.answer_mode == "entry_point":
        return "gtm_entry"
    if strategy.answer_mode == "comparison":
        return "choice_filter"
    return "quick_judgment"


def _resolve_expert_execution_mode(decision_mode: str) -> str:
    configured = get_settings().weifeng_expert_execution_mode
    if configured in {"fast", "deep"}:
        return configured
    if configured == "balanced":
        return "deep" if decision_mode == "deep_screening" else "fast"
    return "deep" if decision_mode == "deep_screening" else "fast"


def _answer_shape_for_decision(*, mode: str, answer_depth: str, answer_mode: str = "") -> str:
    if mode == "deep_screening" or answer_depth == "deep":
        return "deep_screening"
    if answer_mode == "direction_brief":
        return "investor_brief"
    if answer_depth == "short" or mode in {"focused_risk", "focused_validation"}:
        return "short_judgment"
    return "focused_answer"


def _required_nodes_from_cards(card_names: list[str]) -> list[str]:
    mapping = {
        "customer_demand_card": "customer_agent",
        "business_model_card": "business_model_agent",
        "financial_check_card": "business_model_agent",
        "risk_uncertainty_card": "risk_agent",
        "weifeng_special_lens_card": "risk_agent",
        "founder_judgement_card": "customer_agent",
        "technology_route_card": "risk_agent",
        "scenario_fit_card": "customer_agent",
        "commercialization_card": "business_model_agent",
        "production_chain_card": "business_model_agent",
        "channel_service_card": "risk_agent",
        "regional_market_card": "customer_agent",
    }
    nodes: list[str] = []
    for card_name in card_names:
        node = mapping.get(card_name)
        if node and node not in nodes:
            nodes.append(node)
    return nodes or ["customer_agent", "business_model_agent", "risk_agent"]


def _method_contract_from_cards(card_names: list[str]) -> tuple[list[str], list[str]]:
    fields: list[str] = []
    qa: list[str] = []
    if "customer_demand_card" in card_names:
        fields.extend(["payer", "decision_maker", "willingness_to_pay"])
        qa.append("必须讲清楚谁付钱、谁决策、为什么现在愿意付费。")
    if "business_model_card" in card_names:
        fields.extend(["first_transaction", "delivery_model", "asset_for_money_path"])
        qa.append("必须讲清楚第一笔交易怎么发生，以及是否能从 Time for Money 走向 Asset for Money。")
    if "financial_check_card" in card_names:
        fields.extend(["cost_drivers", "cashflow_risk", "minimum_validation_metric"])
        qa.append("必须回到客单价、毛利、获客成本、回款或交付成本中的至少一项。")
    if "risk_uncertainty_card" in card_names or "weifeng_special_lens_card" in card_names:
        fields.extend(["fatal_risk", "stop_condition", "disconfirming_evidence"])
        qa.append("必须给出至少一个反证条件或停止条件。")
    if "founder_judgement_card" in card_names:
        fields.extend(["suitable_team_type", "missing_capabilities"])
        qa.append("必须判断什么团队更适合做，以及缺什么能力。")
    if "technology_route_card" in card_names:
        fields.extend(["technical_route", "route_maturity", "engineering_bottleneck"])
        qa.append("必须讲清技术路线成熟度、工程瓶颈或路线选择陷阱，不能只说技术先进。")
    if "scenario_fit_card" in card_names:
        fields.extend(["first_test_scenario", "scenario_constraints", "replication_risk"])
        qa.append("必须指出第一批最值得验证的具体场景，以及为什么这个场景比泛市场更适合。")
    if "commercialization_card" in card_names:
        fields.extend(["payer_segments", "payment_form", "payback_logic", "transaction_friction"])
        qa.append("必须讲清买单人分层、付费形式、回本逻辑或交易摩擦。")
    if "production_chain_card" in card_names:
        fields.extend(["core_components", "manufacturing_risk", "cost_down_path", "quality_control_risk"])
        qa.append("必须讲清供应链、制造、成本、品控或质保约束。")
    if "channel_service_card" in card_names:
        fields.extend(["channel_owner", "service_radius", "aftersales_pressure", "spare_parts_risk"])
        qa.append("必须讲清渠道、售后、服务半径或备件维修压力。")
    if "regional_market_card" in card_names:
        fields.extend(["regional_fit", "policy_or_subsidy_dependency", "certification_or_localization_risk"])
        qa.append("必须讲清区域差异、政策/补贴/认证依赖，或说明当前公开证据不足。")

    deduped_fields = list(dict.fromkeys(fields))
    deduped_qa = list(dict.fromkeys(qa))
    return deduped_fields, deduped_qa


def _node_is_required(state: AgentState, node_name: str) -> bool:
    required = state.get("expert_nodes_required") or []
    return node_name in required


def _should_use_llm_expert(state: AgentState) -> bool:
    return state.get("expert_execution_mode") == "deep"


def _with_expert_source(state: AgentState, node_name: str, source: str) -> dict[str, str]:
    return {**state.get("expert_node_sources", {}), node_name: source}


def _selected_card_names(state: AgentState) -> set[str]:
    cards = state.get("method_cards") or []
    return {str(card.get("name", "")) for card in cards if isinstance(card, dict)}


def _is_hardware_agri_context(state: AgentState) -> bool:
    text = f"{state.get('user_message', '')} {_target_subject_from_state(state)}"
    card_names = _selected_card_names(state)
    hardware_terms = ("农机", "除草", "机器人", "设备", "硬件", "制造", "量产", "传感器", "底盘")
    return any(term in text for term in hardware_terms) or bool(
        card_names
        & {
            "technology_route_card",
            "scenario_fit_card",
            "production_chain_card",
            "channel_service_card",
        }
    )


def customer_agent_node(state: AgentState) -> AgentState:
    if not _node_is_required(state, "customer_agent"):
        return state
    analysis = _build_local_customer_analysis(state)
    source = "local"
    errors = state.get("errors", [])
    if _should_use_llm_expert(state):
        try:
            with SessionLocal() as db:
                understanding = IndustryQuestionUnderstanding.model_validate(
                    state.get("industry_understanding") or {"target_subject": _target_subject_from_state(state)}
                )
                analysis = industry_expert_skill.analyze_customer_demand(
                    user_message=state["user_message"],
                    understanding=understanding,
                    method_cards=state.get("method_cards") or [],
                    fallback_analysis=analysis,
                    db=db,
                    user_id=state["user_id"],
                    conversation_id=state.get("conversation_id"),
                )
            source = "llm"
        except Exception as exc:
            errors = [*errors, f"customer_agent_llm_failed: {exc}"]
            source = "local_fallback"
    return {
        **state,
        "customer_analysis": analysis.model_dump(),
        "expert_nodes_used": [*state.get("expert_nodes_used", []), "customer_agent"],
        "expert_node_sources": _with_expert_source(state, "customer_agent", source),
        "errors": errors,
    }


def _build_local_customer_analysis(state: AgentState) -> CustomerDemandAnalysis:
    subject = _target_subject_from_state(state) or "这个方向"
    payer = "最早愿意为明确结果付费的目标客户，需要进一步验证"
    user = "目标用户尚未明确，需要从最痛、最愿意配合验证的人群里收窄"
    decision_maker = "预算和采购决策者需要单独确认"
    if "创业" in subject:
        user = "早期创业者、准备融资或正在验证项目的创始人"
        payer = "可能是愿意为一次具体诊断付费的创始人，也可能是创业服务机构"
        decision_maker = "创始人本人通常就是决策者，但付费强度需要验证"
    elif _is_hardware_agri_context(state):
        user = "高附加值作物种植基地、合作社或农服组织的一线作业团队"
        payer = "真正买单人大概率是种植基地老板、合作社负责人或农服组织负责人"
        decision_maker = "采购决策通常由基地经营者、合作社负责人、农机服务组织和经销/补贴渠道共同影响"

    return CustomerDemandAnalysis(
        customer_clarity="medium",
        user=user,
        payer=payer,
        decision_maker=decision_maker,
        pain_strength="medium",
        current_alternatives=(
            ["人工除草", "化学除草", "地膜覆盖", "传统农机或农服外包"]
            if _is_hardware_agri_context(state)
            else ["自己摸索", "免费内容", "千问、豆包等通用模型", "人工顾问或社群"]
        ),
        why_now=(
            "人工成本、农时压力和部分作物的减药/禁药约束让客户更愿意重新计算除草方式。"
            if _is_hardware_agri_context(state)
            else "AI 降低了初步判断和个性化反馈成本，但付费场景仍要靠真实交易验证。"
        ),
        willingness_to_pay="uncertain",
        red_flags=(
            ["客户愿意看演示不等于愿意采购或租赁", "不同作物、地块和农时会让产品复制难度变高"]
            if _is_hardware_agri_context(state)
            else ["愿意提问不等于愿意付费", "目标客户如果过宽，产品和获客都会失焦"]
        ),
        validation_questions=(
            [
                "目标作物和地块里，客户现在每亩除草成本、农时损失和替代方案分别是多少？",
                "采购、租赁、按亩服务三种模式里，哪一种最符合客户现金流和回本周期？",
            ]
            if _is_hardware_agri_context(state)
            else [
                "谁会为一次明确结果付费，付费动作背后的预算、决策链和替代方案是什么？",
                "用户现在不用这个方案时，替代方案是什么？",
            ]
        ),
        confidence="medium",
    )


def business_model_agent_node(state: AgentState) -> AgentState:
    if not _node_is_required(state, "business_model_agent"):
        return state
    analysis = _build_local_business_model_analysis(state)
    source = "local"
    errors = state.get("errors", [])
    if _should_use_llm_expert(state):
        try:
            with SessionLocal() as db:
                understanding = IndustryQuestionUnderstanding.model_validate(
                    state.get("industry_understanding") or {"target_subject": _target_subject_from_state(state)}
                )
                customer = CustomerDemandAnalysis.model_validate(state.get("customer_analysis") or {})
                analysis = industry_expert_skill.analyze_business_model(
                    user_message=state["user_message"],
                    understanding=understanding,
                    customer_analysis=customer,
                    method_cards=state.get("method_cards") or [],
                    fallback_analysis=analysis,
                    db=db,
                    user_id=state["user_id"],
                    conversation_id=state.get("conversation_id"),
                )
            source = "llm"
        except Exception as exc:
            errors = [*errors, f"business_model_agent_llm_failed: {exc}"]
            source = "local_fallback"
    return {
        **state,
        "business_model_analysis": analysis.model_dump(),
        "expert_nodes_used": [*state.get("expert_nodes_used", []), "business_model_agent"],
        "expert_node_sources": _with_expert_source(state, "business_model_agent", source),
        "errors": errors,
    }


def _build_local_business_model_analysis(state: AgentState) -> BusinessModelAnalysis:
    subject = _target_subject_from_state(state) or "这个方向"
    if _is_hardware_agri_context(state):
        return BusinessModelAnalysis(
            first_transaction=f"围绕 {subject} 的第一笔交易更适合从按亩服务、季节租赁或区域样板客户开始，而不是直接大规模卖断设备。",
            pricing_model="设备销售 / 租赁 / 按亩服务可以并行测算，但第一阶段要用回本周期和亩均毛利筛掉伪需求。",
            delivery_model="需要把设备、操作培训、备件、远程诊断、经销商维修和农忙期响应打成一套交付系统。",
            repeatability="medium",
            scalability="medium",
            assetization_potential="medium",
            time_for_money_risk="如果售后、调度和现场维修都靠人工硬扛，规模越大越容易被服务成本吃掉利润。",
            asset_for_money_path="沉淀按作物/地块的作业参数、视觉数据、售后 SOP、备件体系和经销商培训体系。",
            main_bottleneck="回本周期、田间可靠性、渠道售后和备件响应能否同时跑通。",
            confidence="medium",
        )
    return BusinessModelAnalysis(
        first_transaction=f"围绕 {subject} 做一次可收费的小闭环，例如一次诊断、一次评估或一个明确交付物。",
        pricing_model="按次 / 服务包 / 订阅的轻量组合，第一版先用按次付费验证。",
        delivery_model="早期可以服务化交付，但必须把过程沉淀为方法卡、案例库、评估规则和数据。",
        repeatability="medium",
        scalability="medium",
        assetization_potential="medium",
        time_for_money_risk="如果每次都靠人工深度判断，会退化成 Time for Money 的咨询生意。",
        asset_for_money_path="把高频问题、判断框架、案例复盘和风险反证沉淀成可复用资产。",
        main_bottleneck="第一笔交易是否真实发生，以及交付过程能否被产品化。",
        confidence="medium",
    )


def risk_agent_node(state: AgentState) -> AgentState:
    if not _node_is_required(state, "risk_agent"):
        return state
    analysis = _build_local_risk_disconfirmation_analysis(state)
    source = "local"
    errors = state.get("errors", [])
    if _should_use_llm_expert(state):
        try:
            with SessionLocal() as db:
                understanding = IndustryQuestionUnderstanding.model_validate(
                    state.get("industry_understanding") or {"target_subject": _target_subject_from_state(state)}
                )
                customer = CustomerDemandAnalysis.model_validate(state.get("customer_analysis") or {})
                business = BusinessModelAnalysis.model_validate(state.get("business_model_analysis") or {})
                analysis = industry_expert_skill.analyze_risk_disconfirmation(
                    user_message=state["user_message"],
                    understanding=understanding,
                    customer_analysis=customer,
                    business_model_analysis=business,
                    method_cards=state.get("method_cards") or [],
                    fallback_analysis=analysis,
                    db=db,
                    user_id=state["user_id"],
                    conversation_id=state.get("conversation_id"),
                )
            source = "llm"
        except Exception as exc:
            errors = [*errors, f"risk_agent_llm_failed: {exc}"]
            source = "local_fallback"
    return {
        **state,
        "risk_disconfirmation_analysis": analysis.model_dump(),
        "expert_nodes_used": [*state.get("expert_nodes_used", []), "risk_agent"],
        "expert_node_sources": _with_expert_source(state, "risk_agent", source),
        "errors": errors,
    }


def _build_local_risk_disconfirmation_analysis(state: AgentState) -> RiskDisconfirmationAnalysis:
    subject = _target_subject_from_state(state) or "this_direction"
    dynamic = build_dynamic_disconfirmation_strategy(_project_profile_from_industry_state(state, subject))
    return _risk_from_dynamic_strategy(subject, dynamic)


def _project_profile_from_industry_state(state: AgentState, subject: str) -> ProjectProfile:
    understanding = state.get("industry_understanding") or {}
    business = state.get("business_model_analysis") or {}
    customer = state.get("customer_analysis") or {}
    return ProjectProfile(
        project_name=subject,
        one_liner=subject,
        industry=subject,
        target_customers=[customer.get("payer") or customer.get("user") or ""],
        target_users=[customer.get("user") or ""],
        pain_points=customer.get("red_flags") or [],
        solution=subject,
        product_form=subject,
        core_features=[],
        business_model=business.get("pricing_model") or business.get("first_transaction") or "",
        pricing=business.get("pricing_model") or "",
        competition=customer.get("current_alternatives") or [],
        advantages=[],
        team="",
        current_progress="",
        financing_plan="",
        use_of_funds="",
        missing_info=understanding.get("missing_info") or [],
        source_pages={},
    )


def _risk_from_dynamic_strategy(subject: str, strategy: dict) -> RiskDisconfirmationAnalysis:
    tests = strategy.get("disconfirmation_tests") or []
    disconfirming_evidence = [item.get("disconfirming_signal", "") for item in tests if item.get("disconfirming_signal")]
    validation_tests = [item.get("validation_method", "") for item in tests if item.get("validation_method")]
    evidence_required = [item.get("evidence_required", "") for item in tests if item.get("evidence_required")]
    primary_uncertainties = strategy.get("primary_uncertainties") or ["关键假设尚未明确"]
    fatal_risk = f"{subject} 最需要反证的是：{primary_uncertainties[0]}"
    recommended_action = (
        f"先围绕 {strategy.get('project_type', 'general_project')} 类型项目最脆弱的假设做验证。"
        "验证方法跟着项目类型走，不固定套用一种用户访谈或试用动作。"
    )
    return RiskDisconfirmationAnalysis(
        fatal_risk=fatal_risk,
        risk_level="high",
        disconfirming_evidence=disconfirming_evidence,
        stop_conditions=disconfirming_evidence[:2],
        reversible_risks=primary_uncertainties[:2],
        irreversible_risks=disconfirming_evidence[:2],
        validation_tests=validation_tests,
        recommended_action=recommended_action,
        confidence="medium" if evidence_required else "low",
    )


def investor_synthesis_node(state: AgentState) -> AgentState:
    synthesis = _build_local_investor_synthesis(state)
    source = "local"
    errors = state.get("errors", [])
    if _should_use_llm_expert(state):
        try:
            with SessionLocal() as db:
                understanding = IndustryQuestionUnderstanding.model_validate(
                    state.get("industry_understanding") or {"target_subject": _target_subject_from_state(state)}
                )
                customer = CustomerDemandAnalysis.model_validate(state.get("customer_analysis") or {})
                business = BusinessModelAnalysis.model_validate(state.get("business_model_analysis") or {})
                risk = RiskDisconfirmationAnalysis.model_validate(state.get("risk_disconfirmation_analysis") or {})
                synthesis = industry_expert_skill.synthesize_investor_judgment(
                    user_message=state["user_message"],
                    understanding=understanding,
                    customer_analysis=customer,
                    business_model_analysis=business,
                    risk_disconfirmation_analysis=risk,
                    fallback_synthesis=synthesis,
                    db=db,
                    user_id=state["user_id"],
                    conversation_id=state.get("conversation_id"),
                )
            source = "llm"
        except Exception as exc:
            errors = [*errors, f"investor_synthesis_llm_failed: {exc}"]
            source = "local_fallback"
    return {
        **state,
        "investor_synthesis": synthesis.model_dump(),
        "expert_node_sources": _with_expert_source(state, "investor_synthesis", source),
        "errors": errors,
    }


def _build_local_investor_synthesis(state: AgentState) -> InvestorSynthesis:
    subject = _target_subject_from_state(state) or "这个方向"
    customer = CustomerDemandAnalysis.model_validate(state.get("customer_analysis") or {})
    business = BusinessModelAnalysis.model_validate(state.get("business_model_analysis") or {})
    risk = RiskDisconfirmationAnalysis.model_validate(state.get("risk_disconfirmation_analysis") or {})

    judgment_level = "谨慎关注"
    if risk.risk_level == "low" and customer.willingness_to_pay in {"proven", "likely"}:
        judgment_level = "值得关注"
    if risk.risk_level == "high" and customer.willingness_to_pay == "weak":
        judgment_level = "暂不建议"

    fatal_risk = risk.fatal_risk or "关键风险还没有被明确拆出来，需要先补客户和付费验证。"
    bet_condition = (
        risk.validation_tests[0]
        if risk.validation_tests
        else "先拿到真实用户愿意付费、愿意复用、愿意提供案例的证据，再继续投入。"
    )
    stop_condition = (
        risk.stop_conditions[0]
        if risk.stop_conditions
        else "如果用户只愿意表达兴趣，不愿意付费或提供真实资料，就先暂停重投入。"
    )
    next_action = risk.recommended_action or "先做小额验证，不要直接重投入。"

    core_reasons = [
        customer.red_flags[0] if customer.red_flags else "客户和付款人仍需要收窄。",
        business.main_bottleneck or "第一笔交易和交付成本需要跑通。",
        fatal_risk,
    ]
    key_assumptions = [
        customer.validation_questions[0] if customer.validation_questions else "目标客户愿意为明确结果付费。",
        business.asset_for_money_path or "交付过程能沉淀为可复用资产。",
        risk.disconfirming_evidence[0] if risk.disconfirming_evidence else "没有出现推翻判断的关键反证。",
    ]
    action_attitude = "小额验证"
    if judgment_level == "值得关注":
        action_attitude = "继续尽调"
    elif judgment_level == "暂不建议":
        action_attitude = "回避"
    disconfirming_signal = risk.disconfirming_evidence[0] if risk.disconfirming_evidence else stop_condition
    synthesis = InvestorSynthesis(
        judgment_level=judgment_level,
        action_attitude=action_attitude,
        one_line_judgment=f"{subject} 可以看，但现在不适合重注；先验证客户是否真的愿意为判断和交付结果付费。",
        core_reasons=core_reasons,
        key_assumptions=key_assumptions,
        key_assumption=key_assumptions[0],
        fatal_risk=fatal_risk,
        disconfirming_signal=disconfirming_signal,
        bet_condition=bet_condition,
        stop_condition=stop_condition,
        next_action=next_action,
        next_validation_action=next_action,
        confidence="medium",
    )
    return synthesis


def opportunity_analysis_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    plan = IndustryAnalysisPlan.model_validate(state["analysis_plan"])
    opportunity_analysis = _build_lightweight_opportunity_analysis(understanding, plan)
    return {
        **state,
        "opportunity_notes": [item.model_dump() for item in opportunity_analysis.opportunities],
        "opportunity_analysis": opportunity_analysis.model_dump(),
    }


def risk_analysis_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    plan = IndustryAnalysisPlan.model_validate(state["analysis_plan"])
    opportunity_analysis = IndustryOpportunityAnalysis.model_validate(state["opportunity_analysis"])
    risk_analysis = _build_lightweight_risk_analysis(understanding, plan, opportunity_analysis)
    return {
        **state,
        "risk_notes": [item.model_dump() for item in risk_analysis.risks],
        "risk_analysis": risk_analysis.model_dump(),
    }


def evidence_search_node(state: AgentState) -> AgentState:
    force_deep_analysis = bool(state.get("force_deep_analysis") or state.get("answer_level") == "industry_deep")
    if not force_deep_analysis and not should_use_evidence_search(state["user_message"]):
        return {
            **state,
            "evidence_summary": {
                "used": False,
                "provider": "deepseek_web_search",
                "summary": "",
                "reason": "Question does not require external evidence.",
            },
        }

    understanding = state.get("industry_understanding") or {}
    target_subject = state.get("target_subject") or understanding.get("target_subject")
    question_type = state.get("question_type") or understanding.get("question_type")
    query = build_evidence_search_query(
        user_message=state["user_message"],
        target_subject=target_subject,
        question_type=question_type,
    )
    try:
        with SessionLocal() as db:
            evidence = LLMGateway().search_web_summary(
                query,
                db=db,
                user_id=state["user_id"],
                conversation_id=state.get("conversation_id"),
            )
        return {**state, "evidence_summary": evidence}
    except Exception as exc:
        return {
            **state,
            "evidence_summary": {
                "used": False,
                "provider": "deepseek_web_search",
                "summary": "",
                "query": query,
                "error": str(exc),
            },
            "errors": [*state.get("errors", []), f"evidence_search_failed: {exc}"],
        }


def answer_writer_node(state: AgentState) -> AgentState:
    answer = _enforce_target_subject(state, _write_answer(state))
    strategy = IndustryAnswerStrategy.model_validate(state.get("answer_strategy") or {})
    markdown = _write_dynamic_markdown(state, answer, strategy)
    return {
        **state,
        "industry_expert_answer": answer.model_dump(),
        "assistant_content": markdown,
        "markdown": markdown,
    }


def qa_guard_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    answer = IndustryExpertAnswer.model_validate(state["industry_expert_answer"])
    try:
        with SessionLocal() as db:
            qa = industry_expert_skill.check_industry_answer(
                user_message=state["user_message"],
                understanding=understanding,
                answer=answer,
                db=db,
                user_id=state["user_id"],
                conversation_id=state.get("conversation_id"),
            )
    except Exception as exc:
        qa = IndustryExpertQA(
            passed=False,
            issues=[f"QA checker skipped: {exc}"],
            score=100,
            need_rewrite=False,
            rewrite_instruction="",
        )
    target_subject = _target_subject_from_state(state)
    if target_subject and not _answer_mentions_subject(answer, target_subject):
        qa = IndustryExpertQA(
            passed=False,
            issues=[
                *qa.issues,
                f"回答没有围绕具体对象“{target_subject}”，存在泛化成大行业的风险。",
            ],
            score=min(qa.score, 60),
            score_breakdown=qa.score_breakdown,
            need_rewrite=True,
            rewrite_instruction=(
                f"请重写答案，必须围绕“{target_subject}”这个具体方向分析，"
                "不要泛化成 AI 行业、银发经济等更大的行业。"
            ),
        )
    elif qa.score < 75 and not qa.need_rewrite:
        qa = qa.model_copy(
            update={
                "passed": False,
                "need_rewrite": True,
                "rewrite_instruction": (
                    "请重写答案。回答要更像投资人初筛：先给明确判断，再围绕客户、交易、现金流、"
                    "关键反证和下一步动作展开，不要写成泛泛的咨询报告。"
                ),
            }
        )
    return {**state, "qa_result": qa.model_dump(by_alias=True)}


def rewrite_answer_node(state: AgentState) -> AgentState:
    qa = IndustryExpertQA.model_validate(state["qa_result"])
    answer = _enforce_target_subject(state, _write_answer(state, rewrite_instruction=qa.rewrite_instruction))
    strategy = IndustryAnswerStrategy.model_validate(state.get("answer_strategy") or {})
    markdown = _write_dynamic_markdown(state, answer, strategy, rewrite_instruction=qa.rewrite_instruction)
    return {
        **state,
        "industry_expert_answer": answer.model_dump(),
        "assistant_content": markdown,
        "markdown": markdown,
    }


def save_judgment_node(state: AgentState) -> AgentState:
    answer = IndustryExpertAnswer.model_validate(state["industry_expert_answer"])
    strategy = IndustryAnswerStrategy.model_validate(state.get("answer_strategy") or {"target_subject": answer.industry})
    markdown = state.get("markdown") or _render_fallback_dynamic_answer(answer, strategy)
    legacy = expert_answer_to_legacy_judgment(answer)
    payload = {
        "type": "industry_expert",
        "legacy": legacy.model_dump(),
        "understanding": state.get("industry_understanding"),
        "analysis_plan": state.get("analysis_plan"),
        "decision_mode": state.get("decision_mode"),
        "answer_strategy": state.get("answer_strategy"),
        "method_cards": state.get("method_cards"),
        "expert_nodes_required": state.get("expert_nodes_required"),
        "expert_nodes_used": state.get("expert_nodes_used"),
        "required_output_fields": state.get("required_output_fields"),
        "qa_requirements": state.get("qa_requirements"),
        "customer_analysis": state.get("customer_analysis"),
        "business_model_analysis": state.get("business_model_analysis"),
        "risk_disconfirmation_analysis": state.get("risk_disconfirmation_analysis"),
        "investor_synthesis": state.get("investor_synthesis"),
        "opportunity_analysis": state.get("opportunity_analysis"),
        "risk_analysis": state.get("risk_analysis"),
        "evidence_summary": state.get("evidence_summary"),
        "answer": answer.model_dump(),
        "_qa": state.get("qa_result"),
    }
    with SessionLocal() as db:
        model = IndustryJudgmentModel(
            user_id=state["user_id"],
            conversation_id=state.get("conversation_id"),
            industry=answer.industry,
            judgment_json=payload,
            judgment_markdown=markdown,
        )
        db.add(model)
        if state.get("conversation_id"):
            conversation = db.get(Conversation, state["conversation_id"])
            if conversation and conversation.user_id == state["user_id"]:
                conversation.status = "idle"
        db.commit()
        db.refresh(model)
        return {
            **state,
            "assistant_content": markdown,
            "markdown": markdown,
            "industry_judgment_id": model.id,
            "industry_judgment": legacy.model_dump(),
            "result": {
                "type": "industry_expert",
                "judgment_id": model.id,
                "judgment": legacy.model_dump(),
                "expert": payload,
            },
        }


def route_after_understanding(state: AgentState) -> Literal["ask_clarifying", "plan_analysis"]:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    target_missing = not understanding.target_subject or understanding.target_subject == "未明确"
    if understanding.should_ask_clarifying and target_missing:
        return "ask_clarifying"
    return "plan_analysis"


def route_after_qa(state: AgentState) -> Literal["rewrite_answer", "save_judgment"]:
    qa = IndustryExpertQA.model_validate(state.get("qa_result") or {})
    if qa.need_rewrite and qa.rewrite_instruction:
        return "rewrite_answer"
    return "save_judgment"


def expert_answer_to_legacy_judgment(answer: IndustryExpertAnswer) -> IndustryJudgment:
    return IndustryJudgment(
        industry=answer.industry,
        judgment_level=answer.judgment_level,
        confidence=answer.confidence,
        one_sentence=answer.one_sentence,
        opportunities=[
            Opportunity(point=item.point, explanation=item.explanation) for item in answer.opportunities
        ],
        risks=[Risk(risk=item.risk, explanation=item.explanation) for item in answer.risks],
        suitable_team=answer.suitable_team,
        validation_questions=answer.validation_questions,
        suggested_entry_point=answer.suggested_entry_point,
        final_suggestion=answer.final_suggestion,
    )


def _build_lightweight_plan(user_message: str, understanding: IndustryQuestionUnderstanding) -> IndustryAnalysisPlan:
    focus = understanding.user_focus or ["是否值得继续看", "从哪里切入", "下一步验证什么"]
    dimensions = ["需求真实性", "付费方清晰度", "商业化难度", "竞争强度", "早期切入点", "下一步验证"]
    if understanding.question_type == "business_model":
        dimensions = ["付费方清晰度", "定价与复购", "商业化难度", "销售路径", "下一步验证"]
    elif understanding.question_type == "competition_risk":
        dimensions = ["竞争强度", "替代方案", "差异化壁垒", "资源门槛", "下一步验证"]
    elif understanding.question_type == "entry_point":
        dimensions = ["目标客户聚焦", "早期切入点", "交付复杂度", "验证速度", "团队匹配度"]
    elif understanding.question_type == "validation":
        dimensions = ["关键假设", "需求验证", "付费验证", "渠道验证", "留存/复购验证"]
    return IndustryAnalysisPlan(
        target_subject=understanding.target_subject,
        core_question=user_message,
        analysis_dimensions=dimensions,
        assumptions=understanding.assumptions,
        output_focus=focus,
    )


def _build_lightweight_answer_strategy(
    user_message: str,
    understanding: IndustryQuestionUnderstanding,
) -> IndustryAnswerStrategy:
    text = user_message.strip()
    subject = understanding.target_subject or "未明确"
    question_type = understanding.question_type or "industry_judgment"
    if any(keyword in text for keyword in ["最大风险", "风险", "竞争", "壁垒", "会被质疑"]):
        return _strategy_with_method_cards(
            IndustryAnswerStrategy(
                question_type=question_type,
                target_subject=subject,
                user_goal="判断核心风险",
                answer_mode="focused_risk",
                answer_depth="medium",
                required_angles=["最大风险是什么", "为什么重要", "怎么验证", "怎么降低风险"],
                skip_angles=["完整机会分析", "团队匹配", "融资建议"],
                answer_style="direct",
                opening_instruction="先直接指出最大风险，不要铺陈完整报告。",
            ),
            text,
        )
    if any(keyword in text for keyword in ["商业模式", "怎么收费", "谁付费", "定价", "收入模式", "盈利"]):
        return _strategy_with_method_cards(
            IndustryAnswerStrategy(
                question_type=question_type,
                target_subject=subject,
                user_goal="设计商业模式",
                answer_mode="business_model",
                answer_depth="medium",
                required_angles=["谁付费", "为什么付费", "怎么收费", "先验证什么"],
                skip_angles=["完整市场趋势", "完整团队分析"],
                answer_style="practical",
                opening_instruction="围绕商业模式给出可测试假设。",
            ),
            text,
        )
    if any(keyword in text for keyword in ["怎么切入", "切入点", "先做哪个", "适合切", "从哪切"]):
        return _strategy_with_method_cards(
            IndustryAnswerStrategy(
                question_type=question_type,
                target_subject=subject,
                user_goal="找到早期切入点",
                answer_mode="entry_point",
                answer_depth="medium",
                required_angles=["优先客户", "早期场景", "第一版产品", "验证动作"],
                skip_angles=["完整行业报告", "融资建议"],
                answer_style="practical",
                opening_instruction="先给建议切入点，再解释选择逻辑。",
            ),
            text,
        )
    if any(keyword in text for keyword in ["市场怎么样", "市场如何", "市场空间", "买单", "谁会买", "谁愿意买", "推荐给谁", "往哪些人", "推给谁", "客户群"]):
        return _strategy_with_method_cards(
            IndustryAnswerStrategy(
                question_type=question_type,
                target_subject=subject,
                user_goal="判断市场客群和最早买单人",
                answer_mode="entry_point",
                answer_shape="focused_answer",
                answer_depth="medium",
                required_angles=["目标客群分层", "最早买单人", "推荐顺序", "渠道打法", "验证动作"],
                skip_angles=["重新判断方向值不值得做", "完整行业报告", "重复上一轮总体结论"],
                answer_style="practical",
                opening_instruction="这是连续追问，承接上一轮判断，直接回答市场、买单人和推荐对象，不要重新判断方向值不值得做。",
            ),
            text,
        )
    if any(keyword in text for keyword in ["验证", "下一步", "先验证", "怎么验证"]):
        return _strategy_with_method_cards(
            IndustryAnswerStrategy(
                question_type=question_type,
                target_subject=subject,
                user_goal="明确下一步验证",
                answer_mode="validation_plan",
                answer_depth="short",
                required_angles=["关键假设", "验证方式", "通过标准"],
                skip_angles=["完整机会分析", "完整风险分析"],
                answer_style="actionable",
                opening_instruction="直接给 3-5 个验证动作。",
            ),
            text,
        )
    if any(keyword in text for keyword in ["对比", "哪个更", "怎么选", "还是"]):
        return _strategy_with_method_cards(
            IndustryAnswerStrategy(
                question_type=question_type,
                target_subject=subject,
                user_goal="比较不同方向",
                answer_mode="comparison",
                answer_depth="medium",
                required_angles=["各自适合什么情况", "核心差异", "选择建议"],
                skip_angles=["单一方向完整报告"],
                answer_style="comparative",
                opening_instruction="先给选择建议，再比较差异。",
            ),
            text,
        )
    return _strategy_with_method_cards(
        IndustryAnswerStrategy(
            question_type=question_type,
            target_subject=subject,
            user_goal="判断方向是否值得继续看",
            answer_mode="direction_brief",
            answer_shape="investor_brief",
            answer_depth="medium",
            required_angles=[
                "投资人初筛：先给判断，但只挑最能决定成败的 4-6 个关键假设展开",
                "魏锋判断模式：作为内部判断语言使用，不要把这些词当成固定标题",
                "第一性原理：这件事到底解决什么问题，谁付费，为什么现在愿意付费",
                "GTM 甜蜜点：需求是否已被教育、痛点是否清晰、竞争格局是否尚未固化",
                "Asset for Money：能否沉淀技术、数据、渠道、品牌、客户关系或组织能力",
                "真机会：行业趋势、需求真实性、市场空间里哪个变量最关键",
                "客户到底买不买：目标客户、痛点强度、付费意愿和替代方案是否成立",
                "商业可行性：商业模式、单位经济、增长路径是否跑得通",
                "产业链/价值链：这个具体行业的钱、货、服务和决策权分别卡在哪一环",
                "回本周期：客户买单前要算清一次性投入、运营维护、替代人工或替代方案后的回收时间",
                "渠道/售后：硬件、农业、ToB 等方向必须判断渠道、交付、维修、备件和服务网络会不会拖垮规模化",
                "凭什么赢：竞争格局、产品能力、壁垒、团队匹配里最关键的一项",
                "关键假设/反证：什么信息会推翻当前判断",
                "下注条件：什么证据出现才值得继续投时间、钱和团队",
                "下一步动作：观察、小额试错、继续尽调、回避或信息不足暂不判断",
            ],
            skip_angles=[],
            answer_style="direct",
            should_use_full_report=False,
            opening_instruction=(
                "使用投资人初筛框架作为内部思考：不要逐项展开 12 个维度，"
                "先判断这是不是一个真机会，再挑客户是否购买、商业可行性、产业链/价值链、单位经济、回本周期、渠道/售后、凭什么赢、"
                "关键假设/反证、下注条件和下一步动作中最相关的 4-6 个点回答。"
                "保留魏锋判断模式、第一性原理、GTM 甜蜜点、Asset for Money 这些判断理念，"
                "但不要把这些词当成固定标题或每次必讲的模板。"
                "回答要像老板视角的二次审判，可以用一句凉话收束，但不要鸡汤。"
            ),
        ),
        text,
    )


def _build_lightweight_opportunity_analysis(
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
) -> IndustryOpportunityAnalysis:
    subject = understanding.target_subject
    return IndustryOpportunityAnalysis(
        opportunities=[
            {
                "point": "需求可能存在结构化表达和决策支持缺口",
                "explanation": f"{subject} 如果能把用户的高频、模糊问题转成明确行动建议，就有机会形成使用价值。",
                "implication": "第一版应避免做大而全平台，优先解决一个高频窄场景。",
            },
            {
                "point": "AI 可以降低初步分析和个性化反馈成本",
                "explanation": "如果输出足够具体，AI 能把原本依赖人工经验的初筛、诊断和建议流程产品化。",
                "implication": "产品差异化要落在专用框架、案例沉淀和可执行建议上。",
            },
            {
                "point": "早期可通过小样本真实用户快速验证",
                "explanation": "这类方向通常不需要一开始搭重平台，可以先用服务化方式验证用户是否愿意反复使用或付费。",
                "implication": "先验证需求强度和付费意愿，再扩展功能。",
            },
        ],
        suggested_entry_points=[
            f"围绕 {subject} 找一个最清晰的目标用户群",
            "先做诊断、建议或工作流辅助，而不是直接做完整平台",
            "按项目类型选择验证证据，而不是固定套一种用户访谈动作",
        ],
        early_validation_signals=[
            "用户愿意提供真实案例或数据让你分析",
            "用户愿意为一次具体诊断或结果付费",
            "用户在没有强提醒的情况下再次使用",
        ],
    )


def _build_lightweight_risk_analysis(
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
    opportunity_analysis: IndustryOpportunityAnalysis,
) -> IndustryRiskAnalysis:
    subject = understanding.target_subject
    return IndustryRiskAnalysis(
        risks=[
            {
                "risk": "容易输出泛泛建议",
                "explanation": f"{subject} 如果只是复述通用方法论，用户很快会觉得和千问、豆包等通用模型没有差异。",
                "mitigation": "把回答绑定到具体场景、用户、付费行为和下一步动作。",
            },
            {
                "risk": "付费意愿不一定稳定",
                "explanation": "早期用户可能愿意试用，但不一定愿意持续付费，需要验证结果是否足够刚需。",
                "mitigation": "优先测试按次诊断、轻咨询包或订阅的真实转化。",
            },
            {
                "risk": "竞争门槛可能不在模型调用本身",
                "explanation": "如果只靠模型 API，壁垒较弱，真正壁垒可能来自行业框架、数据、案例和渠道。",
                "mitigation": "沉淀专用评估框架、真实案例库和可复用流程。",
            },
        ],
        red_flags=[
            "目标客户过宽，无法说明第一阶段先服务谁",
            "无法说清楚谁付费、为什么现在付费",
            "输出结果无法明显优于千问、豆包等通用模型",
        ],
        uncertainty_notes=[
            "当前判断基于用户问题和通用创业分析框架，没有使用外部市场数据。",
            f"{subject} 的具体机会强弱仍取决于目标客户、场景和付费验证结果。",
        ],
    )


def _write_dynamic_markdown(
    state: AgentState,
    answer: IndustryExpertAnswer,
    strategy: IndustryAnswerStrategy,
    rewrite_instruction: str | None = None,
) -> str:
    try:
        understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
        plan = IndustryAnalysisPlan.model_validate(state["analysis_plan"])
        opportunity_analysis = IndustryOpportunityAnalysis.model_validate(state["opportunity_analysis"])
        risk_analysis = IndustryRiskAnalysis.model_validate(state["risk_analysis"])
        with SessionLocal() as db:
            markdown = industry_expert_skill.write_dynamic_industry_answer(
                user_message=state["user_message"],
                understanding=understanding,
                plan=plan,
                answer_strategy=strategy,
                opportunity_analysis=opportunity_analysis,
                risk_analysis=risk_analysis,
                structured_answer=answer,
                evidence_summary=state.get("evidence_summary"),
                method_cards=state.get("method_cards") or build_method_card_payload(strategy.selected_cards),
                decision_mode=state.get("decision_mode"),
                customer_analysis=state.get("customer_analysis"),
                business_model_analysis=state.get("business_model_analysis"),
                risk_disconfirmation_analysis=state.get("risk_disconfirmation_analysis"),
                investor_synthesis=state.get("investor_synthesis"),
                recent_messages=state.get("chat_messages", []),
                rewrite_instruction=rewrite_instruction,
                db=db,
                user_id=state["user_id"],
                conversation_id=state.get("conversation_id"),
            )
        markdown = markdown.strip()
        if markdown and not _uses_fixed_report_template(markdown):
            return markdown
        if markdown:
            state.setdefault("errors", []).append("dynamic_answer_used_fixed_report_template")
            with SessionLocal() as db:
                rewritten = industry_expert_skill.write_dynamic_industry_answer(
                    user_message=state["user_message"],
                    understanding=understanding,
                    plan=plan,
                    answer_strategy=strategy,
                    opportunity_analysis=opportunity_analysis,
                    risk_analysis=risk_analysis,
                    structured_answer=answer,
                    evidence_summary=state.get("evidence_summary"),
                    method_cards=state.get("method_cards") or build_method_card_payload(strategy.selected_cards),
                    decision_mode=state.get("decision_mode"),
                    customer_analysis=state.get("customer_analysis"),
                    business_model_analysis=state.get("business_model_analysis"),
                    risk_disconfirmation_analysis=state.get("risk_disconfirmation_analysis"),
                    investor_synthesis=state.get("investor_synthesis"),
                    recent_messages=state.get("chat_messages", []),
                    rewrite_instruction=(
                        "上一版回答使用了固定报告标题。请重写成自然对话式回答，禁止使用："
                        "初步判断、一句话结论、判断等级、主要机会点、主要风险点、适合什么团队、"
                        "最应该验证的 3 个问题、建议切入点、结论。"
                    ),
                    db=db,
                    user_id=state["user_id"],
                    conversation_id=state.get("conversation_id"),
                ).strip()
            if rewritten and not _uses_fixed_report_template(rewritten):
                return rewritten
    except Exception as exc:
        state.setdefault("errors", []).append(f"dynamic_answer_fallback: {exc}")
    return _render_fallback_dynamic_answer(answer, strategy)


def _uses_fixed_report_template(markdown: str) -> bool:
    normalized = markdown.strip()
    hits = sum(1 for marker in FIXED_REPORT_TEMPLATE_MARKERS if marker in normalized)
    internal_hits = sum(1 for marker in INTERNAL_METHOD_TITLE_MARKERS if marker in normalized)
    return hits >= 2 or internal_hits >= 2 or normalized.startswith("# 初步判断")


def _render_fallback_dynamic_answer(answer: IndustryExpertAnswer, strategy: IndustryAnswerStrategy) -> str:
    if strategy.answer_mode == "focused_risk":
        risks = "\n".join(
            f"{index + 1}. {item.risk}：{item.explanation}"
            + (f"\n   建议先这样降低风险：{item.mitigation}" if item.mitigation else "")
            for index, item in enumerate(answer.risks[:3])
        )
        questions = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(answer.validation_questions[:3]))
        return (
            f"我觉得 {answer.industry} 最大风险要优先看这件事：{answer.risks[0].risk if answer.risks else answer.one_sentence}\n\n"
            f"为什么重要：{answer.risks[0].explanation if answer.risks else answer.final_suggestion}\n\n"
            f"可以重点看这几个风险点：\n{risks or '当前信息还不够，需要先补充目标客户和付费场景。'}\n\n"
            f"接下来先验证：\n{questions or '先验证目标客户是否真实愿意付费。'}\n\n"
            f"{answer.disclaimer}"
        )

    if strategy.answer_mode == "business_model":
        questions = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(answer.validation_questions[:3]))
        return (
            f"{answer.industry} 的商业模式不要一开始设计得太重，建议先把“谁付费、为什么付费、怎么收费”跑通。\n\n"
            f"谁付费：优先找痛点强、能快速决策、愿意为明确结果付费的人群。\n\n"
            f"为什么付费：要把价值落到一个可感知结果上，比如节省时间、提升转化、降低试错成本或获得更确定的判断。\n\n"
            f"怎么收费：早期可以先用按次诊断、轻咨询包或小额订阅测试，不急着做复杂套餐。\n\n"
            f"先验证：\n{questions or '先验证用户是否愿意为一次具体结果付费。'}\n\n"
            f"{answer.disclaimer}"
        )

    if strategy.answer_mode == "entry_point":
        entry_points = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(answer.validation_questions[:3]))
        return (
            f"如果要做 {answer.industry}，我建议先从一个窄场景切入：{answer.suggested_entry_point}\n\n"
            f"选择逻辑是：早期不要证明整个市场都成立，而是先找到一个需求强、决策快、结果容易验证的小人群。\n\n"
            f"第一步可以这样拆：\n{entry_points or '先选出最脆弱的假设，再用交易数据、成本模型、现场测试或采购链路证据去验证。'}\n\n"
            f"我的判断：{answer.final_suggestion}\n\n"
            f"{answer.disclaimer}"
        )

    if strategy.answer_mode == "validation_plan":
        questions = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(answer.validation_questions[:5]))
        return (
            f"{answer.industry} 现在最该先验证的不是“大市场”，而是这些关键假设：\n\n"
            f"{questions or '1. 用户是否真的有强痛点？\n2. 谁会付费？\n3. 是否存在可重复获客方式？'}\n\n"
            f"验证标准要尽量具体：有人愿意给真实资料、愿意花时间试用、愿意为明确结果付费，才算比口头感兴趣更有价值。\n\n"
            f"{answer.disclaimer}"
        )

    if strategy.answer_mode == "comparison":
        return (
            f"如果是在比较方向，我会先看三件事：谁的付费方更清楚、谁的早期交付更轻、谁更容易拿到第一批真实用户。\n\n"
            f"结合当前问题，我的倾向是：{answer.one_sentence}\n\n"
            f"选择时可以用这三个问题筛：\n"
            f"1. 哪个方向的付费方和预算来源更清楚？\n"
            f"2. 哪个方向更容易拿到能反证核心假设的硬证据？\n"
            f"3. 哪个方向更符合你团队已有资源和交付能力？\n\n"
            f"{answer.final_suggestion}\n\n"
            f"{answer.disclaimer}"
        )

    opportunities = "\n".join(
        f"{index + 1}. {item.point}：{item.explanation}"
        + (f"\n   可以怎么用：{item.implication}" if item.implication else "")
        for index, item in enumerate(answer.opportunities[:3])
    )
    risks = "\n".join(
        f"{index + 1}. {item.risk}：{item.explanation}"
        + (f"\n   降低风险：{item.mitigation}" if item.mitigation else "")
        for index, item in enumerate(answer.risks[:2])
    )
    questions = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(answer.validation_questions[:3]))
    if strategy.answer_shape == "investor_brief" or strategy.answer_mode == "direction_brief":
        return _render_investor_brief_fallback(answer, opportunities, risks, questions)
    return (
        f"我的判断是：{answer.one_sentence}\n\n"
        f"这个方向先别急着按“大赛道”看，真正要看的，是客户到底买不买。"
        f"{'；'.join(answer.reasons[:2]) or answer.final_suggestion}\n\n"
        f"如果把它当成一笔生意来算，关键是这笔账能不能跑通：谁付费、单次付多少、交付成本多重、"
        f"以及现在是不是一个合适的 GTM 节点。做完以后还要看能不能从 Time for Money 走向 Asset for Money，"
        f"也就是沉淀产品能力、数据、案例、渠道或客户关系。沉淀不下来，就容易变成按人头卖时间。\n\n"
        f"我会重点看这几个正向信号：\n{opportunities or '当前信息有限，机会点需要进一步验证。'}\n\n"
        f"同时也要盯住这些关键假设和反证：\n{risks or '当前信息有限，风险点需要进一步补充。'}\n\n"
        f"团队匹配上，{answer.suitable_team or '更适合既懂客户问题、又能快速交付和验证的团队；只会调用模型的团队容易踩坑。'}\n\n"
        f"下一步不要先做完整产品，先验证：\n{questions or '先验证目标客户、付费意愿和可重复获客方式。'}\n\n"
        f"所以我的动作建议是：{answer.final_suggestion or '信息不足，先小额试错，不要重投入。'}\n\n"
        f"{answer.disclaimer}"
    )


def _render_investor_brief_fallback(
    answer: IndustryExpertAnswer,
    opportunities: str,
    risks: str,
    questions: str,
) -> str:
    reasons = "；".join(answer.reasons[:3]) or answer.final_suggestion
    return (
        f"我的判断是：{answer.one_sentence}\n\n"
        f"这个问题不能只看赛道热不热，要先看客户到底买不买、这笔账能不能算清楚、以及现在是不是一个合适的 GTM 节点。"
        f"{reasons}\n\n"
        f"正向看，{opportunities or '当前信息还不够，但如果目标客户有明确预算、现有方案明显低效，并且能形成可验证的交易闭环，这个方向才值得继续看。'}\n\n"
        f"反过来看，{risks or '如果用户只是觉得有帮助但不愿意付费，或者只能靠人工重交付堆结果，这个方向就容易停在 Time for Money，沉淀不出 Asset for Money。'}\n\n"
        f"我会把关键假设压到一个问题上：有没有一类客户愿意为了更好的判断、节省时间或降低损失而真实付费。"
        f"如果拿不到这个证据，后面讲产品、模型和平台都会有点早。再往后看，它还要能从 Time for Money 走向 Asset for Money，"
        f"也就是沉淀方法、数据、案例、渠道或客户关系，而不是一直靠人工时间交付。\n\n"
        f"团队匹配上，{answer.suitable_team or '更适合既懂客户场景、又能快速做交付验证的团队；只会调用模型但没有行业判断和获客能力，容易做成泛工具。'}\n\n"
        f"下一步验证不该套一个固定动作。\n\n"
        f"{questions or '先找这个项目最脆弱的假设，再选择对应证据：AI 工具看替代千问、豆包后的工作流嵌入，硬件看成本、可靠性和售后，消费生意看单店模型、毛利和复购。'}\n\n"
        f"所以我的动作建议是：{answer.final_suggestion or '先小额验证，不要重投入。两到四周内拿不到付费、复购或强需求证据，就先暂停产品化。'}\n\n"
        f"{answer.disclaimer}"
    )


def _write_answer(state: AgentState, rewrite_instruction: str | None = None) -> IndustryExpertAnswer:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    plan = IndustryAnalysisPlan.model_validate(state["analysis_plan"])
    opportunity_analysis = IndustryOpportunityAnalysis.model_validate(state["opportunity_analysis"])
    risk_analysis = IndustryRiskAnalysis.model_validate(state["risk_analysis"])
    with SessionLocal() as db:
        return industry_expert_skill.write_industry_answer(
            user_message=state["user_message"],
            understanding=understanding,
            plan=plan,
            opportunity_analysis=opportunity_analysis,
            risk_analysis=risk_analysis,
            decision_mode=state.get("decision_mode"),
            customer_analysis=state.get("customer_analysis"),
            business_model_analysis=state.get("business_model_analysis"),
            risk_disconfirmation_analysis=state.get("risk_disconfirmation_analysis"),
            investor_synthesis=state.get("investor_synthesis"),
            rewrite_instruction=rewrite_instruction,
            db=db,
            user_id=state["user_id"],
            conversation_id=state.get("conversation_id"),
        )


def _target_subject_from_state(state: AgentState) -> str:
    understanding = state.get("industry_understanding") or {}
    return (state.get("target_subject") or state.get("subject_hint") or understanding.get("target_subject") or "").strip()


def _answer_mentions_subject(answer: IndustryExpertAnswer, target_subject: str) -> bool:
    if not target_subject:
        return True
    text = " ".join(
        [
            answer.one_sentence,
            " ".join(answer.reasons),
            " ".join(item.point + item.explanation for item in answer.opportunities),
            " ".join(item.risk + item.explanation for item in answer.risks),
            answer.suggested_entry_point,
            answer.final_suggestion,
        ]
    )
    return target_subject in text


def _enforce_target_subject(state: AgentState, answer: IndustryExpertAnswer) -> IndustryExpertAnswer:
    target_subject = _target_subject_from_state(state)
    if target_subject and answer.industry != target_subject:
        return answer.model_copy(update={"industry": target_subject})
    return answer


def _set_conversation_status(state: AgentState, status: str) -> None:
    if not state.get("conversation_id"):
        return
    with SessionLocal() as db:
        conversation = db.get(Conversation, state["conversation_id"])
        if conversation and conversation.user_id == state["user_id"]:
            conversation.status = status
            db.commit()


@lru_cache
def build_industry_expert_graph():
    builder = StateGraph(AgentState)
    builder.add_node("load_recent_context", load_recent_context_node)
    builder.add_node("understand_question", understand_question_node)
    builder.add_node("ask_clarifying", ask_clarifying_node)
    builder.add_node("plan_analysis", plan_analysis_node)
    builder.add_node("answer_strategy", answer_strategy_node)
    builder.add_node("decision_mode_selector", decision_mode_selector_node)
    builder.add_node("method_card_selector", method_card_selector_node)
    builder.add_node("customer_agent", customer_agent_node)
    builder.add_node("business_model_agent", business_model_agent_node)
    builder.add_node("risk_agent", risk_agent_node)
    builder.add_node("investor_synthesis", investor_synthesis_node)
    builder.add_node("opportunity_analysis", opportunity_analysis_node)
    builder.add_node("risk_analysis", risk_analysis_node)
    builder.add_node("evidence_search", evidence_search_node)
    builder.add_node("answer_writer", answer_writer_node)
    builder.add_node("qa_guard", qa_guard_node)
    builder.add_node("rewrite_answer", rewrite_answer_node)
    builder.add_node("save_judgment", save_judgment_node)

    builder.add_edge(START, "load_recent_context")
    builder.add_edge("load_recent_context", "understand_question")
    builder.add_conditional_edges(
        "understand_question",
        route_after_understanding,
        {
            "ask_clarifying": "ask_clarifying",
            "plan_analysis": "plan_analysis",
        },
    )
    builder.add_edge("ask_clarifying", END)
    builder.add_edge("plan_analysis", "answer_strategy")
    builder.add_edge("answer_strategy", "decision_mode_selector")
    builder.add_edge("decision_mode_selector", "method_card_selector")
    builder.add_edge("method_card_selector", "customer_agent")
    builder.add_edge("customer_agent", "business_model_agent")
    builder.add_edge("business_model_agent", "risk_agent")
    builder.add_edge("risk_agent", "investor_synthesis")
    builder.add_edge("investor_synthesis", "opportunity_analysis")
    builder.add_edge("opportunity_analysis", "risk_analysis")
    builder.add_edge("risk_analysis", "evidence_search")
    builder.add_edge("evidence_search", "answer_writer")
    builder.add_edge("answer_writer", "qa_guard")
    builder.add_conditional_edges(
        "qa_guard",
        route_after_qa,
        {
            "rewrite_answer": "rewrite_answer",
            "save_judgment": "save_judgment",
        },
    )
    builder.add_edge("rewrite_answer", "save_judgment")
    builder.add_edge("save_judgment", END)
    return builder.compile(checkpointer=get_langgraph_checkpointer())


def run_industry_expert_graph(
    *,
    user_id: str,
    user_message: str,
    conversation_id: str | None = None,
    subject_hint: str | None = None,
    answer_level: str | None = None,
    answer_mode: str | None = None,
    force_deep_analysis: bool = False,
) -> AgentState:
    graph = build_industry_expert_graph()
    initial_state: AgentState = {
        "user_id": user_id,
        "conversation_id": conversation_id,
        "user_message": user_message,
        "subject_hint": subject_hint,
        "answer_level": answer_level,
        "answer_mode": answer_mode,
        "force_deep_analysis": force_deep_analysis,
        "errors": [],
    }
    thread_id = _industry_thread_id(user_id=user_id, conversation_id=conversation_id, user_message=user_message)
    with get_tracer().graph(
        "industry_expert_graph",
        input_data={"conversation_id": conversation_id, "user_message": user_message},
        metadata={"user_id": user_id},
    ) as observation:
        result = graph.invoke(initial_state, config={"configurable": {"thread_id": thread_id}})
        observation.update(output=result)
        return result


def _industry_thread_id(*, user_id: str, conversation_id: str | None, user_message: str) -> str:
    return f"industry:{user_id}:{conversation_id or 'none'}:{abs(hash(user_message))}"
