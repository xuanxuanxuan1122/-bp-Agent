from app.schemas.bp_analysis_schema import BPAnalysis
from app.schemas.industry_expert_schema import IndustryExpertAnswer
from app.schemas.industry_schema import IndustryJudgment
from app.schemas.project_schema import ProjectProfile


def render_industry_judgment(data: IndustryJudgment) -> str:
    opportunities = "\n".join(
        f"{index + 1}. {item.point}：{item.explanation}" for index, item in enumerate(data.opportunities)
    )
    risks = "\n".join(f"{index + 1}. {item.risk}：{item.explanation}" for index, item in enumerate(data.risks))
    questions = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(data.validation_questions))
    return f"""# 行业初步判断：{data.industry}

## 1. 一句话判断
{data.one_sentence}

## 2. 判断等级
- 判断：{data.judgment_level}
- 置信度：{data.confidence}

## 3. 主要机会点
{opportunities or "未明确。"}

## 4. 主要风险点
{risks or "未明确。"}

## 5. 适合什么类型团队做
{data.suitable_team}

## 6. 最应该验证的问题
{questions or "需要进一步补充验证问题。"}

## 7. 建议的切入方式
{data.suggested_entry_point}

## 8. 结论
{data.final_suggestion}

> 以上为基于当前信息的初步判断，不构成投资建议或融资承诺。"""


def render_industry_expert_answer(data: IndustryExpertAnswer) -> str:
    reasons = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(data.reasons))
    opportunities = "\n".join(
        f"{index + 1}. {item.point}：{item.explanation}"
        + (f"\n   - 启示：{item.implication}" if item.implication else "")
        for index, item in enumerate(data.opportunities)
    )
    risks = "\n".join(
        f"{index + 1}. {item.risk}：{item.explanation}"
        + (f"\n   - 应对：{item.mitigation}" if item.mitigation else "")
        for index, item in enumerate(data.risks)
    )
    questions = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(data.validation_questions))
    return f"""# 初步判断：{data.industry}

## 一句话结论
{data.one_sentence}

## 判断等级
- 判断：{data.judgment_level}
- 置信度：{data.confidence}

## 为什么这么判断
{reasons or "当前信息有限，需要进一步验证。"}

## 主要机会点
{opportunities or "当前信息不足，暂未识别出明确机会点。"}

## 主要风险点
{risks or "当前信息不足，暂未识别出明确风险点。"}

## 适合什么团队
{data.suitable_team}

## 最应该验证的 3 个问题
{questions or "需要先补充目标客户、付费方和真实需求场景。"}

## 建议切入点
{data.suggested_entry_point}

## 结论
{data.final_suggestion}

> {data.disclaimer}"""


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


def render_bp_analysis(data: BPAnalysis, profile: ProjectProfile | None = None) -> str:
    project_block = ""
    if profile:
        project_block = f"""## 1. 项目一句话总结
{profile.one_liner}

## 2. 系统识别到的项目信息
- 项目名称：{profile.project_name}
- 所属行业：{profile.industry}
- 目标客户：{"、".join(profile.target_customers) or "未提及"}
- 核心产品：{profile.product_form}
- 商业模式：{profile.business_model}
- 当前阶段：{profile.current_progress}
- 融资计划：{profile.financing_plan}
"""

    score_rows = "\n".join(
        f"| {item.dimension} | {item.score}/5 | {item.reason} |" for item in data.dimension_scores
    )
    problems = "\n\n".join(
        f"### 问题 {index + 1}：{item.problem}\n\n"
        f"严重程度：{item.severity}\n\n"
        f"为什么这是问题：{item.why_it_matters}\n\n"
        f"建议怎么改：{item.suggestion}\n\n"
        f"来源页：{', '.join(str(page) for page in item.source_pages) or '未明确'}"
        for index, item in enumerate(data.top_problems)
    )
    revisions = "\n\n".join(
        f"### {item.page_or_section}\n\n"
        f"当前问题：{item.current_problem}\n\n"
        f"建议修改：{item.suggested_revision}\n\n"
        f"示例：{item.example}"
        for item in data.bp_revision_suggestions
    )
    questions = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(data.founder_questions))
    actions = "\n".join(f"{index + 1}. {item}" for index, item in enumerate(data.next_actions))

    return f"""# BP 初步分析报告

{project_block}
## 3. 总体判断
总分：{data.overall_score}/5

{data.overall_judgment}

## 4. BP 评分
| 维度 | 分数 | 主要问题 |
|---|---:|---|
{score_rows}

## 5. 最大问题排序
{problems or "暂未识别到主要问题。"}

## 6. 每一部分的修改建议
{revisions or "暂未生成修改建议。"}

## 7. 创始人下一步要验证的问题
{questions or "暂未生成验证问题。"}

## 8. 修改优先级
{actions or "暂未生成下一步行动。"}

## 9. 免责声明
以上为基于当前 BP 内容的初步分析，不构成投资建议或融资承诺。"""
