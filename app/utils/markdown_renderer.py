from app.schemas.bp_analysis_schema import BPAnalysis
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


def render_bp_analysis(data: BPAnalysis, profile: ProjectProfile | None = None) -> str:
    project_block = ""
    if profile:
        customers = "、".join(profile.target_customers) or "未提及"
        project_block = f"""## 1. 项目一句话总结
{profile.one_liner}

## 2. 系统识别到的项目信息
- 项目名称：{profile.project_name}
- 所属行业：{profile.industry}
- 目标客户：{customers}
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
    feasibility = _render_project_feasibility(data)

    return f"""# BP 初步分析报告

{project_block}
## 3. 总体判断
总分：{data.overall_score}/5

{data.overall_judgment}

{feasibility}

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
以上为基于当前 BP 内容的初步分析，不构成投资建议或融资承诺。
"""
def _render_project_feasibility(data: BPAnalysis) -> str:
    feasibility = data.project_feasibility
    uncertainties = "\n".join(f"- {item}" for item in feasibility.primary_uncertainties)
    tests = "\n\n".join(
        f"### {index + 1}. {item.hypothesis or '关键假设'}\n\n"
        f"- 反证信号：{item.disconfirming_signal or '暂未明确'}\n"
        f"- 验证方法：{item.validation_method or '暂未明确'}\n"
        f"- 所需证据：{item.evidence_required or '暂未明确'}"
        for index, item in enumerate(feasibility.disconfirmation_tests)
    )
    missing = "\n".join(f"- {item}" for item in feasibility.missing_evidence)
    return f"""## 项目可行性初筛

- 项目类型：{feasibility.project_type}
- 证据等级：{feasibility.evidence_level}
- 可行性判断：{feasibility.feasibility_level}
- 一句话判断：{feasibility.one_sentence_judgment or data.overall_judgment}
- 核心命题：{feasibility.core_thesis or '当前 BP 尚未充分证明。'}
- 关键假设：{feasibility.key_assumption or '当前 BP 尚未充分证明。'}

### 主要不确定性
{uncertainties or '- 当前 BP 未提供足够信息。'}

### 动态反证与验证方法
{tests or '暂未生成动态反证策略。'}

### 当前缺失证据
{missing or '- 暂未明确。'}"""
