from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MethodCard:
    name: str
    purpose: str
    questions: tuple[str, ...]
    output_focus: tuple[str, ...]

    def to_payload(self) -> dict:
        return {
            "name": self.name,
            "purpose": self.purpose,
            "questions": list(self.questions),
            "output_focus": list(self.output_focus),
        }


METHOD_CARDS: dict[str, MethodCard] = {
    "customer_demand_card": MethodCard(
        name="customer_demand_card",
        purpose="先客户后产品，判断需求是不是真痛点、真预算、真决策。",
        questions=(
            "谁是真正的用户、付款人、决策者和影响者？",
            "谁是付款人？预算从哪里来，为什么现在愿意付？",
            "客户现在怎么解决这个问题，替代方案为什么不够好？",
            "这个问题是必须解决，还是只是体验更好一点？",
        ),
        output_focus=(
            "目标客户边界",
            "付费意愿",
            "采购或决策动机",
            "替代方案",
        ),
    ),
    "business_model_card": MethodCard(
        name="business_model_card",
        purpose="先交易后故事，判断这门生意第一笔钱如何发生。",
        questions=(
            "第一笔可收费交易是什么？",
            "收费方式是按次、订阅、项目制、佣金还是结果付费？",
            "交付成本会不会随着客户增长一起变重？",
            "这门生意能不能从 Time for Money 走向 Asset for Money？",
        ),
        output_focus=(
            "收费对象",
            "收费方式",
            "交付复杂度",
            "可沉淀资产",
        ),
    ),
    "technology_route_card": MethodCard(
        name="technology_route_card",
        purpose="判断技术路线是不是适合真实场景，而不是只看技术听起来先进。",
        questions=(
            "当前技术路线是视觉、激光、机械、化学替代、系统集成还是服务调度？",
            "这条路线在真实环境里最容易失效的变量是什么？",
            "性能、成本、可靠性和维护难度之间，哪个变量最卡商业化？",
            "技术领先能不能转化为客户愿意付费的结果？",
        ),
        output_focus=(
            "技术路线",
            "路线成熟度",
            "工程瓶颈",
            "路线选择陷阱",
        ),
    ),
    "scenario_fit_card": MethodCard(
        name="scenario_fit_card",
        purpose="判断第一批场景是否足够窄、足够痛、足够容易验证。",
        questions=(
            "最早应该验证哪一个具体场景，而不是泛泛覆盖整个行业？",
            "这个场景的作业环境、客户预算和替代方案是否支持新产品进入？",
            "不同作物、地形、客户规模或使用条件会不会导致产品难以复制？",
            "什么场景不应该第一批做？",
        ),
        output_focus=(
            "第一测试场景",
            "场景适配",
            "使用约束",
            "复制难度",
        ),
    ),
    "commercialization_card": MethodCard(
        name="commercialization_card",
        purpose="判断市场热度能不能落成真实交易和可持续回款。",
        questions=(
            "最早的买单人是谁，购买理由是降本、增收、合规、效率还是风险控制？",
            "适合卖设备、租赁、按次服务、按亩收费、订阅，还是项目制？",
            "客户的回本周期能不能算清，交易摩擦在哪里？",
            "第一批订单靠什么成交，是渠道、示范田、标杆客户还是补贴？",
        ),
        output_focus=(
            "买单人分层",
            "付费形式",
            "回本周期",
            "交易摩擦",
        ),
    ),
    "production_chain_card": MethodCard(
        name="production_chain_card",
        purpose="判断制造、供应链、品控和成本下降是否会成为真正壁垒或真正拖累。",
        questions=(
            "核心零部件、传感器、执行机构、底盘、电池或算法硬件中，哪一项最卡成本和可靠性？",
            "BOM、良率、备件、库存和质保会不会吃掉毛利？",
            "量产后成本能不能下降，还是售后和返修会同步变重？",
            "已有制造能力能形成壁垒，还是仍缺软件、电控、田间可靠性和服务体系？",
        ),
        output_focus=(
            "核心零部件",
            "制造风险",
            "成本下降路径",
            "品控和质保",
        ),
    ),
    "channel_service_card": MethodCard(
        name="channel_service_card",
        purpose="判断渠道、交付、售后和服务半径会不会拖垮规模化。",
        questions=(
            "最早应该通过直销、经销商、农服组织、合作社还是产业客户进入？",
            "售后响应时间、备件供应和现场维修谁来承担？",
            "渠道愿不愿意卖，卖完以后会不会因为服务压力反噬口碑？",
            "服务半径扩大后，交付成本是下降还是上升？",
        ),
        output_focus=(
            "渠道入口",
            "售后压力",
            "服务半径",
            "备件和维修",
        ),
    ),
    "regional_market_card": MethodCard(
        name="regional_market_card",
        purpose="判断区域市场差异、政策补贴、认证和本地化要求是否影响真实落地。",
        questions=(
            "哪些区域或作物带最先有需求，哪些区域只是概念热？",
            "政策、补贴目录、认证或准入会不会影响客户购买决策？",
            "不同区域的人工成本、土地规模、渠道结构和售后半径有什么差异？",
            "如果要出海，本地化、认证、渠道和服务体系哪个最卡？",
        ),
        output_focus=(
            "区域适配",
            "政策或补贴依赖",
            "认证准入",
            "本地化风险",
        ),
    ),
    "bp_diagnosis_card": MethodCard(
        name="bp_diagnosis_card",
        purpose="判断项目表达是否讲清客户、产品、交易、壁垒和融资逻辑。",
        questions=(
            "第一页是否讲清楚为谁解决什么问题？",
            "商业模式页是否说清谁付费、怎么收费、为什么能复购？",
            "团队页是否证明团队和这件事匹配？",
            "融资页是否把资金用途和下一阶段里程碑讲清楚？",
        ),
        output_focus=(
            "BP 表达缺口",
            "页面修改建议",
            "融资表达边界",
        ),
    ),
    "founder_judgement_card": MethodCard(
        name="founder_judgement_card",
        purpose="定大局、找资源、搭班子，判断人和事是否匹配。",
        questions=(
            "这个方向最需要什么创始人能力？",
            "当前团队缺的是行业、技术、销售、交付还是融资能力？",
            "团队有没有接近第一批客户的资源？",
            "什么人做这件事会明显更有胜率？",
        ),
        output_focus=(
            "团队匹配",
            "资源短板",
            "早期组织能力",
        ),
    ),
    "financial_check_card": MethodCard(
        name="financial_check_card",
        purpose="先现金流后估值，判断单笔交易和现金周转是否健康。",
        questions=(
            "单个客户客单价、毛利、交付成本和回款周期大概是什么样？",
            "获客成本会不会吃掉毛利？",
            "库存、售后、渠道分成或坏账会不会拖垮现金流？",
            "规模变大后边际成本会下降，还是管理复杂度会暴涨？",
        ),
        output_focus=(
            "单位经济",
            "毛利和现金流",
            "回本周期",
            "规模化压力",
        ),
    ),
    "risk_uncertainty_card": MethodCard(
        name="risk_uncertainty_card",
        purpose="先反证后鼓励，找出最可能推翻判断的关键假设。",
        questions=(
            "什么信息会推翻当前判断？",
            "哪些风险是可验证风险，哪些风险是致命风险？",
            "2-4 周内拿不到什么证据，就应该暂缓？",
            "哪些说法现在只是推断，不是事实？",
        ),
        output_focus=(
            "关键反证",
            "致命风险",
            "下注条件",
            "信息边界",
        ),
    ),
    "weifeng_special_lens_card": MethodCard(
        name="weifeng_special_lens_card",
        purpose="用魏锋式老板视角做二次审判，避免热闹概念替代商业判断。",
        questions=(
            "这是结构性机会，还是短期情绪和资本噪音？",
            "如果我是老板，我会把钱、人和时间压在什么证据之后？",
            "这件事的锋芒在哪里，最冷的一句判断是什么？",
            "现在该小额试错、继续尽调、观察，还是回避？",
        ),
        output_focus=(
            "明确态度",
            "下注条件",
            "克制结论",
            "下一步动作",
        ),
    ),
}


_MODE_CARD_MAP: dict[str, tuple[str, ...]] = {
    "direction_brief": (
        "customer_demand_card",
        "business_model_card",
        "commercialization_card",
        "financial_check_card",
        "risk_uncertainty_card",
        "weifeng_special_lens_card",
    ),
    "focused_risk": (
        "risk_uncertainty_card",
        "customer_demand_card",
        "commercialization_card",
        "financial_check_card",
        "weifeng_special_lens_card",
    ),
    "business_model": (
        "customer_demand_card",
        "business_model_card",
        "commercialization_card",
        "financial_check_card",
        "risk_uncertainty_card",
    ),
    "entry_point": (
        "customer_demand_card",
        "business_model_card",
        "commercialization_card",
        "scenario_fit_card",
        "founder_judgement_card",
        "risk_uncertainty_card",
        "weifeng_special_lens_card",
    ),
    "validation_plan": (
        "risk_uncertainty_card",
        "customer_demand_card",
        "commercialization_card",
        "financial_check_card",
        "weifeng_special_lens_card",
    ),
    "comparison": (
        "customer_demand_card",
        "business_model_card",
        "commercialization_card",
        "founder_judgement_card",
        "risk_uncertainty_card",
    ),
}

HARDWARE_KEYWORDS = (
    "农机",
    "机器人",
    "设备",
    "硬件",
    "制造",
    "量产",
    "传感器",
    "激光",
    "视觉",
    "底盘",
    "机械",
    "电池",
    "智能除草",
)

AGRI_SCENARIO_KEYWORDS = (
    "农业",
    "农田",
    "除草",
    "作物",
    "果园",
    "蔬菜",
    "中药材",
    "合作社",
    "农服",
    "种植",
)

COMMERCIALIZATION_KEYWORDS = (
    "市场",
    "买单",
    "客户",
    "收费",
    "租赁",
    "按亩",
    "回本",
    "ROI",
    "商业化",
    "推荐给谁",
    "往哪些人",
    "谁会买",
    "谁愿意买",
)

PRODUCTION_CHAIN_KEYWORDS = (
    "供应链",
    "生产",
    "BOM",
    "零部件",
    "国产化",
    "品控",
    "良率",
    "备件",
    "库存",
    "制造经历",
    "制造经验",
    "质保",
)

CHANNEL_SERVICE_KEYWORDS = (
    "渠道",
    "经销商",
    "售后",
    "维修",
    "服务半径",
    "农服",
    "合作社",
    "推荐",
    "推给谁",
)

REGIONAL_KEYWORDS = (
    "区域",
    "中国",
    "北美",
    "欧洲",
    "出海",
    "海外",
    "补贴",
    "认证",
    "省份",
    "市场怎么样",
    "市场如何",
)


def _append_if_missing(selected: list[str], *card_names: str) -> None:
    for card_name in card_names:
        if card_name in METHOD_CARDS and card_name not in selected:
            selected.append(card_name)


def select_method_cards(*, answer_mode: str, question_type: str, user_message: str) -> list[str]:
    selected = list(_MODE_CARD_MAP.get(answer_mode, _MODE_CARD_MAP["direction_brief"]))
    text = user_message.strip()

    is_hardware = any(keyword in text for keyword in HARDWARE_KEYWORDS)
    is_agri_scenario = any(keyword in text for keyword in AGRI_SCENARIO_KEYWORDS)
    is_market_buyer = question_type == "market_customer" or any(
        keyword in text for keyword in COMMERCIALIZATION_KEYWORDS
    )
    is_manufacturing_context = any(keyword in text for keyword in PRODUCTION_CHAIN_KEYWORDS)

    if is_hardware:
        _append_if_missing(selected, "technology_route_card", "channel_service_card")
    if is_agri_scenario or answer_mode == "entry_point":
        _append_if_missing(selected, "scenario_fit_card")
    if is_market_buyer:
        _append_if_missing(selected, "commercialization_card", "regional_market_card", "channel_service_card")
    if is_manufacturing_context:
        _append_if_missing(
            selected,
            "production_chain_card",
            "technology_route_card",
            "channel_service_card",
            "commercialization_card",
        )
    if any(keyword in text for keyword in CHANNEL_SERVICE_KEYWORDS):
        _append_if_missing(selected, "channel_service_card")
    if any(keyword in text for keyword in REGIONAL_KEYWORDS):
        _append_if_missing(selected, "regional_market_card")

    if any(keyword in text for keyword in ("团队", "创始人", "技术团队", "销售团队", "适合谁")):
        _append_if_missing(selected, "founder_judgement_card")
    if any(keyword in text for keyword in ("现金流", "毛利", "回款", "成本", "客单价", "单位经济", "回本")):
        _append_if_missing(selected, "financial_check_card")
    if question_type in {"competition_risk", "validation"}:
        _append_if_missing(selected, "risk_uncertainty_card")

    deduped: list[str] = []
    for name in selected:
        if name in METHOD_CARDS and name != "bp_diagnosis_card" and name not in deduped:
            deduped.append(name)
    return deduped[:10]


def build_method_card_payload(card_names: list[str]) -> list[dict]:
    return [METHOD_CARDS[name].to_payload() for name in card_names if name in METHOD_CARDS]
