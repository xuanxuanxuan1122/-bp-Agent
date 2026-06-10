from __future__ import annotations

from typing import Any

from app.schemas.project_schema import ProjectProfile


def build_dynamic_disconfirmation_strategy(
    profile: ProjectProfile,
    *,
    context_text: str | None = None,
) -> dict[str, Any]:
    project_type = classify_project_type(profile, context_text=context_text)
    builders = {
        "hardware_agri": _hardware_agri_strategy,
        "hardware_device": _hardware_device_strategy,
        "consumer_restaurant": _consumer_restaurant_strategy,
        "regulated_business": _regulated_strategy,
        "platform_marketplace": _platform_strategy,
        "ai_tool": _ai_tool_strategy,
        "tob_saas": _tob_saas_strategy,
    }
    return builders.get(project_type, _default_strategy)(profile)


def classify_project_type(profile: ProjectProfile, *, context_text: str | None = None) -> str:
    text = _profile_text(profile, context_text)
    if _contains_any(text, ["农机", "农业", "除草", "种植", "农服", "作物", "田间"]):
        if _contains_any(text, ["机器人", "设备", "硬件", "履带", "机器"]):
            return "hardware_agri"
    if _contains_any(text, ["餐饮", "日料", "外卖", "外送", "私域", "门店", "单店", "厨房"]):
        return "consumer_restaurant"
    if _contains_any(text, ["医疗", "医药", "金融", "保险", "教育", "合规", "牌照", "资质", "监管"]):
        return "regulated_business"
    if _contains_any(text, ["平台", "撮合", " marketplace", "marketplace", "双边", "供需", "入驻"]):
        return "platform_marketplace"
    if _contains_any(text, ["ai", "大模型", "智能体", "agent", "模型", "知识库"]):
        return "ai_tool"
    if _contains_any(text, ["saas", "订阅", "企业服务", "to b", "tob", "crm", "erp"]):
        return "tob_saas"
    if _contains_any(text, ["硬件", "设备", "机器人", "制造", "供应链", "bom", "量产"]):
        return "hardware_device"
    return "general_project"


def _hardware_agri_strategy(profile: ProjectProfile) -> dict[str, Any]:
    return _strategy(
        profile,
        project_type="hardware_agri",
        primary_uncertainties=[
            "真实作业环境下的效果是否稳定",
            "设备/服务回本周期是否能被客户接受",
            "渠道、备件和售后网络是否扛得住农时压力",
        ],
        tests=[
            _test(
                "田间效果假设",
                "真实地块里除净率、伤苗率、漏草率或作业效率持续达不到客户作业标准。",
                "选定一种作物、一个典型地块和一种高频杂草，连续记录田间作业结果、返工率和客户验收标准。",
                "连续作业记录、客户验收反馈、故障和返工日志。",
            ),
            _test(
                "单位经济假设",
                "扣除设备折旧、人工、能耗、运输、备件、质保和渠道分成后，按亩服务或长租模型毛利被吃掉。",
                "拆一台设备一个作业季能覆盖的亩数、单亩收费、单亩成本、回本周期和现金流压力。",
                "单亩成本表、折旧模型、服务报价、回款周期。",
            ),
            _test(
                "售后交付假设",
                "农忙期故障响应、备件和维修半径无法满足客户对农时的要求。",
                "模拟关键故障场景，测算备件到达、远程诊断、现场维修和替换模块的实际响应时间。",
                "故障响应记录、备件清单、服务网点或经销商能力证明。",
            ),
        ],
    )


def _hardware_device_strategy(profile: ProjectProfile) -> dict[str, Any]:
    return _strategy(
        profile,
        project_type="hardware_device",
        primary_uncertainties=[
            "BOM 和量产良率能否支撑目标毛利",
            "核心部件供应是否稳定",
            "售后和质保成本是否可控",
        ],
        tests=[
            _test(
                "量产成本假设",
                "小批量样机可用，但 BOM、良率、返修和质保成本让规模化毛利不成立。",
                "拆 BOM、良率爬坡、关键部件替代方案、质保损耗和库存压力。",
                "BOM 表、供应商报价、试产良率、返修率。",
            ),
            _test(
                "交付可靠性假设",
                "设备在客户现场稳定性不足，售后成本超过销售毛利可承受范围。",
                "做连续运行、极端环境和客户现场交付测试，记录停机、返修和维护工时。",
                "现场运行日志、故障分类、维修工时和备件消耗。",
            ),
        ],
    )


def _consumer_restaurant_strategy(profile: ProjectProfile) -> dict[str, Any]:
    return _strategy(
        profile,
        project_type="consumer_restaurant",
        primary_uncertainties=[
            "单店或单品模型能否跑通",
            "供应链、损耗和履约是否吞噬毛利",
            "复购是否来自真实偏好而不是新鲜感",
        ],
        tests=[
            _test(
                "单店/单品模型假设",
                "客单价、毛利、出品效率、履约成本或租金/厨房成本无法同时达标。",
                "拆单店模型或单品模型：单品毛利、备餐效率、损耗率、配送成本和目标客群复购，而不是只看试吃反馈。",
                "单品成本卡、毛利表、损耗记录、履约时长、复购数据。",
            ),
            _test(
                "供应链假设",
                "核心食材价格、稳定性、损耗或替代方案无法支撑持续出品。",
                "测试核心食材两条供应线、价格波动、冷链和出品一致性。",
                "供应商报价、损耗记录、替代食材测试、客户反馈。",
            ),
            _test(
                "私域复购假设",
                "用户愿意尝鲜，但无法形成稳定复购和转介绍。",
                "按客户分层观察复购周期、推荐意愿、菜单更新响应和客诉原因。",
                "复购 cohort、私域触达响应、客诉和退款记录。",
            ),
        ],
    )


def _regulated_strategy(profile: ProjectProfile) -> dict[str, Any]:
    return _strategy(
        profile,
        project_type="regulated_business",
        primary_uncertainties=[
            "资质、牌照或监管路径是否可达",
            "采购决策链和信任门槛是否过高",
            "合规成本是否改变商业模型",
        ],
        tests=[
            _test(
                "合规准入假设",
                "核心业务依赖的资质、牌照、备案或监管要求无法满足。",
                "梳理目标地区监管清单、准入流程、责任边界和外部专业意见。",
                "资质清单、监管咨询记录、合规成本和周期评估。",
            ),
            _test(
                "采购信任假设",
                "决策链条过长，客户需要的临床、教学、风控或合规背书无法在当前阶段提供。",
                "拆决策者、使用者、合规/法务/财务角色和每一层需要的证明材料。",
                "采购流程图、试点准入要求、关键角色访谈纪要。",
            ),
        ],
    )


def _platform_strategy(profile: ProjectProfile) -> dict[str, Any]:
    return _strategy(
        profile,
        project_type="platform_marketplace",
        primary_uncertainties=[
            "供给和需求能否同时冷启动",
            "网络效应是否真实存在",
            "获客和补贴成本是否可控",
        ],
        tests=[
            _test(
                "双边流动性假设",
                "一边愿意入驻，另一边没有足够频次和转化，平台只剩目录或中介。",
                "分别验证供给侧上架动机、需求侧成交频次、匹配效率和履约质量。",
                "供需转化漏斗、成交记录、匹配时长、履约投诉。",
            ),
            _test(
                "冷启动成本假设",
                "补贴、地推或运营成本过高，无法形成自然留存和复用。",
                "拆首单成本、复购/复用、供给留存和补贴退出后的交易变化。",
                "CAC、补贴率、复购率、供给留存。",
            ),
        ],
    )


def _ai_tool_strategy(profile: ProjectProfile) -> dict[str, Any]:
    return _strategy(
        profile,
        project_type="ai_tool",
        primary_uncertainties=[
            "相对千问、豆包等通用模型是否有明确差异",
            "是否嵌入用户工作流而不是一次性新鲜感",
            "是否能沉淀数据、案例、流程或组织能力资产",
        ],
        tests=[
            _test(
                "替代方案假设",
                "用户认为千问、豆包等通用模型已经足够解决问题，垂直产品没有明显增量。",
                "用同一任务对比千问、豆包等通用模型输出和产品输出，观察用户是否愿意把真实工作流迁入产品。",
                "对比任务结果、用户选择理由、工作流迁移记录。",
            ),
            _test(
                "持续使用假设",
                "用户只在首次尝鲜使用，后续不把它作为固定工作工具。",
                "观察关键任务的重复使用、保存/导出/协作行为和主动回来频次。",
                "留存 cohort、关键功能复用、真实任务完成记录。",
            ),
            _test(
                "资产化假设",
                "交付结果无法沉淀成专用数据、案例、流程或判断框架，仍然只是一次次人工服务。",
                "拆每次交付后能复用的模板、数据、案例标签和自动化流程比例。",
                "复用资产清单、自动化比例、人工介入工时。",
            ),
        ],
    )


def _tob_saas_strategy(profile: ProjectProfile) -> dict[str, Any]:
    return _strategy(
        profile,
        project_type="tob_saas",
        primary_uncertainties=[
            "预算方和采购流程是否清楚",
            "产品是否嵌入核心流程",
            "续费和扩张是否成立",
        ],
        tests=[
            _test(
                "预算采购假设",
                "使用者认可，但预算方、采购流程、合规审查或安全要求卡住成交。",
                "拆使用者、决策者、预算方和采购流程，并验证每一层的通过条件。",
                "采购流程、预算来源、合同/安全审查要求。",
            ),
            _test(
                "续费扩张假设",
                "首年靠项目推动，后续没有稳定续费、增购或部门扩张。",
                "观察上线后的活跃席位、关键流程覆盖、部门扩张和续费触发因素。",
                "活跃账号、流程覆盖率、续费/增购记录。",
            ),
        ],
    )


def _default_strategy(profile: ProjectProfile) -> dict[str, Any]:
    return _strategy(
        profile,
        project_type="general_project",
        primary_uncertainties=[
            "客户/付费方是否足够清楚",
            "第一笔交易是否能成立",
            "交付和增长是否可复制",
        ],
        tests=[
            _test(
                "客户与付费方假设",
                "BP 里的使用者、决策者和付费者无法对应到同一个可成交链路。",
                "拆真实购买链路：谁发起、谁使用、谁审批、谁付款、谁承担失败风险。",
                "客户链路图、预算来源、采购/下单记录。",
            ),
            _test(
                "交易成立假设",
                "客户认可问题存在，但不认可当前价格、交付方式或购买时机。",
                "用报价、合同条款、采购周期或服务包设计验证真实交易阻力。",
                "报价反馈、合同推进记录、流失原因。",
            ),
            _test(
                "复制增长假设",
                "每个客户都需要重新定制，交付工时和获客成本无法随规模下降。",
                "拆单个客户交付工时、可复用模块、渠道线索质量和复购/转介绍来源。",
                "交付工时表、复用模块清单、渠道转化数据。",
            ),
        ],
    )


def _strategy(
    profile: ProjectProfile,
    *,
    project_type: str,
    primary_uncertainties: list[str],
    tests: list[dict[str, str]],
) -> dict[str, Any]:
    return {
        "project_type": project_type,
        "evidence_level": _evidence_level(profile),
        "primary_uncertainties": primary_uncertainties,
        "disconfirmation_tests": tests,
        "evidence_standards": [
            "能被 BP 原文、客户材料、合同、数据或运营记录支撑的才作为事实。",
            "无法从 BP 支撑的信息只能写成待验证假设。",
            "验证方法要服务于项目最脆弱的假设，不固定套用一种用户访谈或试用动作。",
        ],
    }


def _test(hypothesis: str, signal: str, method: str, evidence: str) -> dict[str, str]:
    return {
        "hypothesis": hypothesis,
        "disconfirming_signal": signal,
        "validation_method": method,
        "evidence_required": evidence,
    }


def _profile_text(profile: ProjectProfile, context_text: str | None = None) -> str:
    values: list[str] = [
        profile.project_name,
        profile.one_liner,
        profile.industry,
        " ".join(profile.target_customers),
        " ".join(profile.target_users),
        " ".join(profile.pain_points),
        profile.solution,
        profile.product_form,
        " ".join(profile.core_features),
        profile.business_model,
        profile.pricing,
        " ".join(profile.competition),
        " ".join(profile.advantages),
        profile.current_progress,
        context_text or "",
    ]
    return " ".join(value for value in values if value).lower()


def _contains_any(text: str, needles: list[str]) -> bool:
    return any(needle.lower() in text for needle in needles)


def _evidence_level(profile: ProjectProfile) -> str:
    signals = 0
    if profile.current_progress and profile.current_progress != "未提及":
        signals += 1
    if profile.business_model and profile.business_model != "未提及":
        signals += 1
    if profile.pricing and profile.pricing != "未提及":
        signals += 1
    if profile.competition:
        signals += 1
    if profile.team and profile.team != "未提及":
        signals += 1
    if signals >= 4:
        return "medium"
    if signals >= 2:
        return "weak"
    return "insufficient"
