from typing import Any

from app.schemas.bp_analysis_schema import BPAnalysis, DimensionScore, RevisionSuggestion, TopProblem
from app.schemas.project_schema import ProjectProfile


def render_project_profile(profile: ProjectProfile) -> str:
    customers = "、".join(profile.target_customers) or "未提及"
    users = "、".join(profile.target_users) or "未提及"
    missing = "\n".join(f"- {item}" for item in profile.missing_info) or "- 暂未识别到明显缺失项"
    return f"""我已识别到你的项目大致是：

- 项目名称：{profile.project_name}
- 所属行业：{profile.industry}
- 一句话说明：{profile.one_liner}
- 目标客户：{customers}
- 实际用户：{users}
- 核心产品：{profile.product_form}
- 商业模式：{profile.business_model}
- 当前阶段：{profile.current_progress}
- 融资计划：{profile.financing_plan}

当前 BP 里还需要重点补齐：
{missing}
"""


def render_bp_analysis(
    data: BPAnalysis,
    profile: ProjectProfile | None = None,
    *,
    qa_result: dict[str, Any] | None = None,
) -> str:
    return f"""# BP 诊断

{_render_report_basis_note(qa_result)}
## 先看结论

{_render_compact_conclusion(data, profile)}

## 关键问题怎么改

{_render_issue_cards(data)}

## 建议修改顺序

{_render_revision_order(data)}

## 投资人最可能追问

{_render_investor_questions(data)}

{_render_project_snapshot(profile)}

## 附：评分卡

| 维度 | 分数 | 严重度 | 主要诊断 |
|---|---:|---|---|
{_render_score_rows(data)}

{_render_missing_information(data)}

## 免责声明

以上为基于当前 BP 内容的初步诊断，不构成投资建议、融资承诺或确定性判断。"""


def _render_report_basis_note(qa_result: dict[str, Any] | None) -> str:
    if not qa_result or qa_result.get("pass", True):
        return ""
    return """## 报告说明

本报告基于当前 BP 内容生成。如果 BP 中没有提供客户、财务、合同、试点、资质或融资条款等材料，相关判断会按“信息缺失”处理。
"""


def _render_compact_conclusion(data: BPAnalysis, profile: ProjectProfile | None) -> str:
    project_name = profile.project_name if profile and profile.project_name else "这个项目"
    return f"""- 项目：{project_name}
- 当前判断：{data.one_sentence_judgment or data.overall_judgment}
- 投递状态：{_readiness_label(data.send_readiness.status)}
- 主要依据：{_positive_signal(data)}
- 先补哪一块：{_next_decision_gate(data)}

{data.investor_first_reaction or data.overall_judgment}"""


def _render_issue_cards(data: BPAnalysis) -> str:
    problems = _priority_problems(data)[:4]
    if problems:
        return "\n\n".join(_render_problem_card(data, problem) for problem in problems)
    return _render_feasibility_fallback(data)


def _render_problem_card(data: BPAnalysis, problem: TopProblem) -> str:
    priority = _priority_from_severity(problem.severity)
    pages = _format_pages(problem.source_pages)
    related_dimension = _find_related_dimension(data, problem)
    related_revision = _find_related_revision(data, problem)
    rewrite = _specific_rewrite(problem, related_dimension, related_revision)
    diagnosis = _dimension_diagnosis(related_dimension)
    diagnosis_sentence = f"BP 现在呈现出来的是：{diagnosis}。" if diagnosis else ""

    return (
        f"### {priority} {problem.problem}\n\n"
        f"{pages}。{diagnosis_sentence}这个问题会卡住判断，因为{problem.why_it_matters}"
        f"具体改法：{rewrite}"
    )


def _render_feasibility_fallback(data: BPAnalysis) -> str:
    feasibility = data.project_feasibility
    if feasibility.disconfirmation_tests:
        test = feasibility.disconfirmation_tests[0]
        return (
            f"### P0 {test.hypothesis or '关键假设还没被证明'}\n\n"
            f"当前 BP 还没有把项目继续推进的核心假设讲透。"
            f"需要重点验证：{test.validation_method or '补充真实业务证据'}。"
            f"如果出现这个信号，就要谨慎：{test.disconfirming_signal or '关键证据长期无法补齐'}。"
            f"应该补上的材料是：{test.evidence_required or '客户、产品、交易或财务证据'}。"
        )
    return "暂未识别到 P0/P1 级关键问题。建议先补齐客户、商业模式、进展证据和融资计划，再重新诊断。"


def _specific_rewrite(
    problem: TopProblem,
    dimension: DimensionScore | None,
    revision: RevisionSuggestion | None,
) -> str:
    candidates = [
        problem.suggestion,
        revision.suggested_revision if revision else "",
        revision.example if revision else "",
        dimension.suggestion if dimension else "",
        dimension.example_revision if dimension else "",
    ]
    useful = _dedupe([item for item in candidates if item and item != "未提及"])
    if not useful:
        return "把这一页改成“结论 + 证据 + 下一步”的结构，先讲清楚投资人需要判断的事实，再放解释材料。"
    return "；".join(useful[:3]) + "。"


def _render_revision_order(data: BPAnalysis) -> str:
    actions: list[str] = []
    actions.extend(problem.suggestion for problem in _priority_problems(data)[:4] if problem.suggestion)
    actions.extend(data.send_readiness.must_fix_before_send)
    actions.extend(item.target for item in data.revision_roadmap if item.target)
    actions.extend(data.project_feasibility.missing_evidence)
    unique_actions = _dedupe(action for action in actions if action and action != "未提及")[:6]
    if not unique_actions:
        return "1. 先补齐客户、商业模式、进展证据和融资计划，再做第二轮 BP 修改。"
    return "\n".join(f"{index}. {action}" for index, action in enumerate(unique_actions, start=1))


def _render_investor_questions(data: BPAnalysis) -> str:
    if not data.investor_questions:
        fallback = _dedupe(data.founder_questions)[:4]
        return "\n".join(f"- {item}" for item in fallback) or "暂未生成投资人追问。"
    rows = []
    for item in data.investor_questions[:4]:
        prepare = f"准备方式：{item.how_to_prepare}" if item.how_to_prepare else "准备方式：补充对应证据。"
        pages = _format_pages(item.related_pages)
        rows.append(f"- {item.question}（{pages}，{prepare}）")
    return "\n".join(rows)


def _render_project_snapshot(profile: ProjectProfile | None) -> str:
    if not profile:
        return ""
    customers = "、".join(profile.target_customers) or "未提及"
    return f"""## 附：项目概览

- 项目名称：{profile.project_name}
- 所属行业：{profile.industry}
- 一句话说明：{profile.one_liner}
- 目标客户：{customers}
- 核心产品：{profile.product_form}
- 商业模式：{profile.business_model}
- 当前阶段：{profile.current_progress}
- 融资计划：{profile.financing_plan}
"""


def _render_score_rows(data: BPAnalysis) -> str:
    rows = []
    for item in _scorecard_dimensions(data):
        diagnosis = item.diagnosis or item.reason or item.why_it_matters or "未提及"
        rows.append(f"| {item.dimension} | {_format_score(item.score)}/5 | {_severity_label(item.severity)} | {diagnosis} |")
    return "\n".join(rows) or "| 暂未生成 | - | - | 暂未生成评分卡 |"


def _render_missing_information(data: BPAnalysis) -> str:
    missing = _dedupe([*data.missing_information, *data.data_quality_issues])
    if not missing:
        return ""
    rows = "\n".join(f"- {item}" for item in missing)
    return f"""## 附：还缺哪些材料

{rows}
"""


def _find_related_dimension(data: BPAnalysis, problem: TopProblem) -> DimensionScore | None:
    text = f"{problem.problem} {problem.why_it_matters} {problem.suggestion}"
    scored = [
        (sum(1 for token in _dimension_tokens(item.dimension) if token and token in text), item)
        for item in data.dimension_scores
    ]
    scored = [item for item in scored if item[0] > 0]
    if scored:
        return sorted(scored, key=lambda item: item[0], reverse=True)[0][1]
    high_dimensions = [item for item in data.dimension_scores if item.severity == "high"]
    return high_dimensions[0] if high_dimensions else None


def _find_related_revision(data: BPAnalysis, problem: TopProblem) -> RevisionSuggestion | None:
    text = f"{problem.problem} {problem.suggestion}"
    for item in data.bp_revision_suggestions:
        haystack = f"{item.page_or_section} {item.current_problem} {item.suggested_revision}"
        if any(token in haystack for token in _problem_tokens(text)):
            return item
    return data.bp_revision_suggestions[0] if data.bp_revision_suggestions else None


def _dimension_tokens(value: str) -> list[str]:
    return [part for part in value.replace("与", " ").replace("和", " ").replace("、", " ").split() if len(part) >= 2]


def _problem_tokens(value: str) -> list[str]:
    separators = ["与", "和", "、", "，", "。", "；", "：", "不", "没", "未"]
    for separator in separators:
        value = value.replace(separator, " ")
    return [part for part in value.split() if len(part) >= 2]


def _dimension_diagnosis(dimension: DimensionScore | None) -> str:
    if not dimension:
        return ""
    return dimension.diagnosis or dimension.reason or ""


def _positive_signal(data: BPAnalysis) -> str:
    candidates = [
        item
        for item in data.dimension_scores
        if item.score >= 3 and item.severity != "high" and (item.diagnosis or item.reason)
    ]
    if candidates:
        best = sorted(candidates, key=lambda item: item.score, reverse=True)[0]
        return best.diagnosis or best.reason
    if data.project_feasibility.core_thesis:
        return data.project_feasibility.core_thesis
    return "当前 BP 已提供部分项目基础信息，但继续看的理由还需要用客户、交易或产品验证来支撑。"


def _next_decision_gate(data: BPAnalysis) -> str:
    if data.send_readiness.must_fix_before_send:
        return data.send_readiness.must_fix_before_send[0]
    if data.top_problems:
        return data.top_problems[0].suggestion
    if data.project_feasibility.disconfirmation_tests:
        test = data.project_feasibility.disconfirmation_tests[0]
        return test.evidence_required or test.validation_method or "补充关键假设验证证据"
    return "先补齐客户、单位经济和融资里程碑，再判断是否继续推进。"


def _priority_problems(data: BPAnalysis) -> list[TopProblem]:
    return sorted(
        data.top_problems,
        key=lambda item: {"high": 0, "medium": 1, "low": 2}.get(item.severity, 1),
    )


def _scorecard_dimensions(data: BPAnalysis) -> list[DimensionScore]:
    important = [
        item
        for item in data.dimension_scores
        if item.severity == "high" or item.score <= 2.5
    ]
    if not important:
        important = sorted(data.dimension_scores, key=lambda item: item.score)[:6]
    return important[:6]


def _dedupe(items) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        text = str(item).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def _readiness_label(status: str) -> str:
    labels = {
        "not_ready": "暂不建议投递",
        "revise_before_send": "修改关键问题后再投",
        "ready_for_soft_send": "可先发熟人或顾问试反馈",
        "ready_for_investor_send": "可正式投递",
    }
    return labels.get(status, status or "未明确")


def _severity_label(severity: str) -> str:
    labels = {"high": "高", "medium": "中", "low": "低"}
    return labels.get(severity, severity or "中")


def _priority_from_severity(severity: str) -> str:
    if severity == "high":
        return "P0"
    if severity == "low":
        return "P2"
    return "P1"


def _format_pages(pages: list[int]) -> str:
    return "、".join(f"第{page}页" for page in pages) if pages else "页码未明确"


def _format_score(value: float) -> str:
    rounded = round(float(value), 1)
    return str(int(rounded)) if rounded.is_integer() else str(rounded)
