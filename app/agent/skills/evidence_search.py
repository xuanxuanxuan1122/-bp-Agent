from __future__ import annotations


_EVIDENCE_KEYWORDS = (
    "最近",
    "最新",
    "政策",
    "监管",
    "法规",
    "融资",
    "投资",
    "并购",
    "上市",
    "竞品",
    "竞争对手",
    "有哪些玩家",
    "谁在做",
    "市场规模",
    "增长数据",
    "行业报告",
    "公开数据",
    "新闻",
    "公司",
    "案例",
    "价格",
    "补贴",
)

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
    if any(keyword in message for keyword in _EVIDENCE_KEYWORDS):
        return True
    if any(pattern in message for pattern in _PLAIN_JUDGMENT_PATTERNS):
        return False
    return False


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
        user_message.strip(),
    ]
    return " ".join(part for part in parts if part)
