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
        "financial_check_card",
        "risk_uncertainty_card",
        "weifeng_special_lens_card",
    ),
    "focused_risk": (
        "risk_uncertainty_card",
        "customer_demand_card",
        "financial_check_card",
        "weifeng_special_lens_card",
    ),
    "business_model": (
        "customer_demand_card",
        "business_model_card",
        "financial_check_card",
        "risk_uncertainty_card",
    ),
    "entry_point": (
        "customer_demand_card",
        "business_model_card",
        "founder_judgement_card",
        "risk_uncertainty_card",
        "weifeng_special_lens_card",
    ),
    "validation_plan": (
        "risk_uncertainty_card",
        "customer_demand_card",
        "financial_check_card",
        "weifeng_special_lens_card",
    ),
    "comparison": (
        "customer_demand_card",
        "business_model_card",
        "founder_judgement_card",
        "risk_uncertainty_card",
    ),
}


def select_method_cards(*, answer_mode: str, question_type: str, user_message: str) -> list[str]:
    selected = list(_MODE_CARD_MAP.get(answer_mode, _MODE_CARD_MAP["direction_brief"]))
    text = user_message.strip()

    if any(keyword in text for keyword in ("团队", "创始人", "技术团队", "销售团队", "适合谁")):
        selected.append("founder_judgement_card")
    if any(keyword in text for keyword in ("现金流", "毛利", "回款", "成本", "客单价", "单位经济")):
        selected.append("financial_check_card")
    if question_type in {"competition_risk", "validation"}:
        selected.append("risk_uncertainty_card")

    deduped: list[str] = []
    for name in selected:
        if name in METHOD_CARDS and name not in deduped:
            deduped.append(name)
    return deduped[:5]


def build_method_card_payload(card_names: list[str]) -> list[dict]:
    return [METHOD_CARDS[name].to_payload() for name in card_names if name in METHOD_CARDS]
