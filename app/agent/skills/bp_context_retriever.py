from __future__ import annotations

from app.agent.skills.bp_question_analyzer import analyze_bp_question
from app.schemas.bp_conversation_schema import BPContextSnippet, BPQuestionUnderstanding


_SECTION_KEYWORDS = {
    "商业模式": ("商业模式", "收费", "付费", "定价", "收入", "盈利", "毛利", "复购", "渠道"),
    "市场空间": ("市场规模", "市场空间", "TAM", "SAM", "SOM", "CAGR", "行业规模", "增速"),
    "客户痛点": ("客户", "用户", "痛点", "需求", "决策人", "预算", "使用者", "付费方"),
    "竞争壁垒": ("竞争", "竞品", "壁垒", "护城河", "替代方案", "优势", "差异化"),
    "融资表达": ("融资", "资金用途", "估值", "轮次", "里程碑", "财务预测"),
    "首页": ("项目名称", "一句话", "融资计划", "联系方式", "愿景", "封面"),
}


def retrieve_bp_context(
    user_message: str,
    parsed_pages: list[dict],
    *,
    question: BPQuestionUnderstanding | None = None,
    max_pages: int = 4,
) -> list[BPContextSnippet]:
    if not parsed_pages:
        return []

    question = question or analyze_bp_question(user_message)
    keywords = _keywords_for_question(user_message, question)
    if not keywords and question.target_section == "整体":
        return [
            BPContextSnippet(
                page_no=int(page.get("page_number") or page.get("page_no") or index + 1),
                section_title=str(page.get("possible_section") or page.get("section") or ""),
                text=_clip_text(str(page.get("text") or "").strip()),
                match_reason="未命中具体模块，默认提供前几页上下文",
            )
            for index, page in enumerate(parsed_pages[:max_pages])
            if str(page.get("text") or "").strip()
        ]
    scored: list[tuple[int, BPContextSnippet]] = []

    for page in parsed_pages:
        page_no = int(page.get("page_number") or page.get("page_no") or 0)
        text = str(page.get("text") or "").strip()
        section = str(page.get("possible_section") or page.get("section") or "")
        if not text:
            continue
        score, reason = _score_page(text, section, keywords, question.target_section)
        if score <= 0 and page_no == 1 and question.target_section == "首页":
            score, reason = 2, "首页问题优先匹配第 1 页"
        if score > 0:
            scored.append(
                (
                    score,
                    BPContextSnippet(
                        page_no=page_no,
                        section_title=section,
                        text=_clip_text(text),
                        match_reason=reason,
                    ),
                )
            )

    scored.sort(key=lambda item: (-item[0], item[1].page_no))
    return [snippet for _, snippet in scored[:max_pages]]


def _keywords_for_question(user_message: str, question: BPQuestionUnderstanding) -> tuple[str, ...]:
    section_keywords = _SECTION_KEYWORDS.get(question.target_section, ())
    message_terms = tuple(term for term in _SECTION_KEYWORDS.get("整体", ()) if term in user_message)
    return tuple(dict.fromkeys([*section_keywords, *message_terms]))


def _score_page(text: str, section: str, keywords: tuple[str, ...], target_section: str) -> tuple[int, str]:
    score = 0
    reasons: list[str] = []
    if target_section and target_section != "整体":
        section_alias = target_section.replace("空间", "").replace("表达", "")
        if section_alias and (section_alias in section or section_alias in text[:120]):
            score += 3
            reasons.append(f"匹配目标模块：{target_section}")
    matched = [keyword for keyword in keywords if keyword and keyword in text]
    if matched:
        score += len(matched)
        reasons.append("命中关键词：" + "、".join(matched[:4]))
    return score, "；".join(reasons)


def _clip_text(text: str, max_chars: int = 1600) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n[该页内容已截断]"
