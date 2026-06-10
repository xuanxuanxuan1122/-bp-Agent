from __future__ import annotations

from app.schemas.bp_conversation_schema import BPQuestionUnderstanding


_FULL_ANALYSIS_WORDS = ("完整诊断", "全面分析", "完整分析", "分析报告", "按投资人视角分析", "有哪些不足")
_REWRITE_WORDS = ("怎么改", "重写", "改写", "优化表达", "这一页怎么写", "第一页怎么写", "替换表达")
_BUSINESS_MODEL_WORDS = ("商业模式", "收费", "付费", "定价", "收入", "复购", "毛利")
_MARKET_WORDS = ("市场规模", "市场空间", "市场逻辑", "TAM", "SAM", "SOM", "行业规模")
_CUSTOMER_WORDS = ("客户", "用户", "痛点", "需求", "付费方", "决策人")
_COMPETITION_WORDS = ("竞争", "竞品", "壁垒", "护城河", "替代方案")
_FINANCING_WORDS = ("融资", "资金用途", "估值", "轮次", "投资人")
_PAGE_WORDS = ("第一页", "首页", "封面", "第1页", "第 1 页", "这一页", "这页")


def analyze_bp_question(user_message: str) -> BPQuestionUnderstanding:
    text = user_message.strip()
    compact = text.replace(" ", "")

    if _contains_any(text, _FULL_ANALYSIS_WORDS) or _contains_any(compact, _FULL_ANALYSIS_WORDS):
        return BPQuestionUnderstanding(
            question_type="bp_full_diagnosis",
            target_section="整体",
            needs_full_analysis=True,
            answer_focus=["总体判断", "分维度问题", "修改优先级"],
        )

    if _contains_any(text, _REWRITE_WORDS) or _contains_any(compact, _REWRITE_WORDS):
        section = _target_section(text)
        return BPQuestionUnderstanding(
            question_type="bp_page_rewrite" if _contains_any(text, _PAGE_WORDS) or section == "首页" else "bp_revision_request",
            target_section=section,
            needs_rewrite=True,
            answer_focus=["指出问题", "建议改法", "可替换表达"],
        )

    section = _target_section(text)
    question_type = {
        "商业模式": "bp_business_model",
        "市场空间": "bp_market_logic",
        "客户痛点": "bp_customer_pain",
        "竞争壁垒": "bp_competition_moat",
        "融资表达": "bp_financing",
        "首页": "bp_page_rewrite",
    }.get(section, "bp_follow_up")

    return BPQuestionUnderstanding(
        question_type=question_type,
        target_section=section,
        needs_page_reference=True,
        answer_focus=["直接判断", "BP 依据", "修改建议"],
    )


def _target_section(text: str) -> str:
    if _contains_any(text, _BUSINESS_MODEL_WORDS):
        return "商业模式"
    if _contains_any(text, _MARKET_WORDS):
        return "市场空间"
    if _contains_any(text, _CUSTOMER_WORDS):
        return "客户痛点"
    if _contains_any(text, _COMPETITION_WORDS):
        return "竞争壁垒"
    if _contains_any(text, _FINANCING_WORDS):
        return "融资表达"
    if _contains_any(text, _PAGE_WORDS):
        return "首页"
    return "整体"


def _contains_any(text: str, words: tuple[str, ...]) -> bool:
    return any(word in text for word in words)
