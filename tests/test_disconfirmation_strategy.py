from app.agent.skills.disconfirmation_strategy import build_dynamic_disconfirmation_strategy
from app.schemas.project_schema import ProjectProfile


def _profile(**kwargs):
    data = {
        "project_name": "Demo",
        "one_liner": "Demo project",
        "industry": "",
        "target_customers": [],
        "target_users": [],
        "pain_points": [],
        "solution": "",
        "product_form": "",
        "core_features": [],
        "business_model": "",
        "pricing": "",
        "competition": [],
        "advantages": [],
        "team": "",
        "current_progress": "",
        "financing_plan": "",
        "use_of_funds": "",
        "missing_info": [],
        "source_pages": {},
    }
    data.update(kwargs)
    return ProjectProfile(**data)


def test_hardware_agri_strategy_uses_field_unit_economics_and_service_tests():
    strategy = build_dynamic_disconfirmation_strategy(
        _profile(
            industry="智能农机",
            one_liner="面向高附加值作物的智能除草机器人",
            product_form="履带式智能除草机器人",
            business_model="设备销售、长租和按亩服务",
        )
    )

    joined = "\n".join(item["validation_method"] for item in strategy["disconfirmation_tests"])

    assert strategy["project_type"] == "hardware_agri"
    assert "田间" in joined
    assert "BOM" in joined or "成本" in joined
    assert "售后" in joined or "备件" in joined
    assert "20 个" not in joined
    assert "至少 3 个" not in joined


def test_restaurant_consumer_strategy_uses_single_store_and_supply_chain_tests():
    strategy = build_dynamic_disconfirmation_strategy(
        _profile(
            industry="餐饮",
            one_liner="上海高端日料外送和私域会员服务",
            product_form="高端日料外送",
            business_model="预订制套餐、会员复购和私域运营",
        )
    )

    joined = "\n".join(item["validation_method"] for item in strategy["disconfirmation_tests"])

    assert strategy["project_type"] == "consumer_restaurant"
    assert "单店模型" in joined or "单品模型" in joined
    assert "毛利" in joined
    assert "复购" in joined
    assert "供应链" in joined or "损耗" in joined
    assert "20 个" not in joined
    assert "至少 3 个" not in joined


def test_ai_tool_strategy_uses_workflow_asset_and_substitution_tests_not_fixed_user_trial():
    strategy = build_dynamic_disconfirmation_strategy(
        _profile(
            industry="AI 工具",
            one_liner="为创业者提供 AI 项目判断和商业分析",
            product_form="AI 对话智能体",
            business_model="订阅和按次深度分析",
        )
    )

    joined = "\n".join(item["validation_method"] for item in strategy["disconfirmation_tests"])

    assert strategy["project_type"] == "ai_tool"
    assert "千问" in joined or "豆包" in joined
    assert "工作流" in joined or "复用资产" in joined or "数据资产" in joined
    assert "20 个" not in joined
    assert "至少 3 个" not in joined
