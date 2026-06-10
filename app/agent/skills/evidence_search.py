from __future__ import annotations


_EVIDENCE_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "recency_news": (
        "最近",
        "最新",
        "新闻",
        "近期",
        "现在",
        "今年",
    ),
    "policy_regulatory": (
        "政策",
        "监管",
        "法规",
        "合规",
        "准入",
        "补贴",
        "补贴目录",
        "政府采购",
    ),
    "competitor_market": (
        "竞品",
        "竞争对手",
        "有哪些玩家",
        "谁在做",
        "公司在做",
        "市场规模",
        "增长数据",
        "行业报告",
        "公开数据",
        "市场份额",
        "渗透率",
    ),
    "financing_capital": (
        "融资",
        "投资",
        "并购",
        "上市",
        "上市公司",
        "估值",
        "IPO",
    ),
    "pricing_unit_economics": (
        "价格",
        "售价",
        "客单价",
        "服务费",
        "租赁价格",
        "订阅价格",
        "按次收费",
        "按亩收费",
        "回本周期",
        "ROI",
        "渠道分成",
    ),
    "standards_certification": (
        "认证",
        "标准",
        "牌照",
        "CE",
        "FDA",
        "ISO",
        "资质",
        "准入门槛",
    ),
    "supply_chain": (
        "核心部件",
        "核心零部件",
        "供应链",
        "国产化",
        "量产",
        "BOM",
        "上游",
        "下游",
        "渠道",
        "经销商",
        "备件",
    ),
    "regional_expansion": (
        "出海",
        "海外",
        "北美",
        "欧洲",
        "东南亚",
        "区域",
        "本地化",
    ),
}

_PLAIN_JUDGMENT_PATTERNS = (
    "值得做吗",
    "值不值得做",
    "这个方向怎么样",
    "最大风险是什么",
    "怎么切入",
    "先验证什么",
)


def should_use_evidence_search(user_message: str) -> bool:
    message = (user_message or "").strip()
    if not message:
        return False
    if detect_evidence_categories(message):
        return True
    if any(pattern in message for pattern in _PLAIN_JUDGMENT_PATTERNS):
        return False
    return False


def detect_evidence_categories(user_message: str) -> list[str]:
    message = (user_message or "").strip()
    if not message:
        return []
    if any(pattern in message for pattern in _PLAIN_JUDGMENT_PATTERNS) and not any(
        keyword in message for keywords in _EVIDENCE_CATEGORY_KEYWORDS.values() for keyword in keywords
    ):
        return []
    categories: list[str] = []
    for category, keywords in _EVIDENCE_CATEGORY_KEYWORDS.items():
        if any(keyword in message for keyword in keywords):
            categories.append(category)
    return categories


def build_evidence_search_query(
    *,
    user_message: str,
    target_subject: str | None,
    question_type: str | None,
) -> str:
    subject = (target_subject or "").strip()
    parts = [
        "公开资料",
        subject or "相关行业",
        question_type or "industry_judgment",
        "证据类别",
        ",".join(detect_evidence_categories(user_message)),
        user_message.strip(),
    ]
    return " ".join(part for part in parts if part)
