from app.schemas.bp_analysis_schema import BPAnalysis
from app.utils.markdown_renderer import render_bp_analysis


def test_bp_report_renders_project_feasibility_disconfirmation_tests():
    analysis = BPAnalysis(
        overall_score=3.0,
        overall_judgment="BP 表达有基础，但项目可行性证据不足。",
        project_feasibility={
            "project_type": "hardware_agri",
            "evidence_level": "weak",
            "feasibility_level": "谨慎推进",
            "one_sentence_judgment": "智能除草机器人要先证明田间效果、回本周期和售后网络。",
            "core_thesis": "高附加值作物除草存在替代人工的机会。",
            "key_assumption": "客户能接受按亩服务或长租后的回本周期。",
            "primary_uncertainties": ["田间可靠性", "售后响应", "单位经济"],
            "disconfirmation_tests": [
                {
                    "hypothesis": "田间效果假设",
                    "disconfirming_signal": "真实地块里除净率和伤苗率无法达标。",
                    "validation_method": "记录连续真实地块作业结果、返工率和客户验收标准。",
                    "evidence_required": "田间作业日志和客户验收反馈。",
                }
            ],
            "evidence_standards": ["不能把 BP 未证明的信息写成事实。"],
            "missing_evidence": ["缺少真实作业数据"],
        },
    )

    markdown = render_bp_analysis(analysis)

    assert "先看结论" in markdown
    assert "关键问题怎么改" in markdown
    assert "田间效果假设" in markdown
    assert "真实地块" in markdown
    assert "20 个" not in markdown
    assert "至少 3 个" not in markdown


def test_bp_report_renders_investor_readiness_questions_and_roadmap():
    analysis = BPAnalysis(
        overall_score=2.8,
        overall_judgment="项目方向有机会，但 BP 还不适合正式投递。",
        one_sentence_judgment="先修客户付费和单位经济，再考虑投递。",
        investor_first_reaction="投资人会先怀疑谁付费、付多少钱、为什么现在买。",
        send_readiness={
            "status": "revise_before_send",
            "reason": "P0 问题会影响投资人判断商业化路径。",
            "must_fix_before_send": ["客户与付费方", "单位经济"],
        },
        dimension_scores=[
            {
                "dimension": "客户与付费方",
                "score": 2,
                "weight": 0.12,
                "severity": "high",
                "diagnosis": "BP 只写了企业客户，没有拆使用者、决策者和预算来源。",
                "evidence_pages": [3],
                "bp_evidence": [
                    {
                        "page": 3,
                        "quote": "面向企业客户提供智能服务",
                        "interpretation": "客户口径过宽。",
                    }
                ],
                "sub_checks": [
                    {"name": "付费方", "status": "missing", "comment": "未说明谁付费。"}
                ],
                "why_it_matters": "无法判断商业化路径。",
                "suggestion": "补充付费方、决策链和预算来源。",
                "example_revision": "优先服务年营收 5000 万以上的制造企业销售负责人。",
            }
        ],
        top_problems=[
            {
                "problem": "客户与付费方不清楚",
                "severity": "high",
                "why_it_matters": "会影响商业化判断。",
                "source_pages": [3],
                "suggestion": "重写客户页。",
            }
        ],
        investor_questions=[
            {
                "question": "谁是第一批愿意付费的客户？",
                "why_investor_asks": "BP 没有证明付费路径。",
                "related_pages": [3],
                "how_to_prepare": "准备客户画像和购买链路。",
            }
        ],
        revision_roadmap=[
            {
                "step": 1,
                "priority": "P0",
                "target": "重写客户与付费方",
                "reason": "当前无法判断商业化路径。",
                "expected_output": "客户画像、购买链路和预算来源。",
            }
        ],
        missing_information=["预算来源"],
        data_quality_issues=["市场规模缺少来源"],
    )

    markdown = render_bp_analysis(analysis)

    assert "先看结论" in markdown
    assert "投递状态" in markdown
    assert "revise_before_send" not in markdown
    assert "谁是第一批愿意付费的客户？" in markdown
    assert "关键问题怎么改" in markdown
    assert "建议修改顺序" in markdown
    assert "市场规模缺少来源" in markdown


def test_bp_report_renders_quality_notice_when_qa_fails():
    analysis = BPAnalysis(
        overall_score=3,
        overall_judgment="BP 有基础，但证据不足。",
        dimension_scores=[],
    )

    markdown = render_bp_analysis(
        analysis,
        qa_result={
            "pass": False,
            "issues": ["项目可行性字段为空", "关键问题缺少原文依据"],
            "need_rewrite": False,
        },
    )

    assert "质量提示" not in markdown
    assert "项目可行性字段为空" not in markdown
    assert "关键问题缺少原文依据" not in markdown
    assert "报告说明" in markdown
    assert "基于当前 BP 内容生成" in markdown


def test_bp_report_uses_boss_reading_path_instead_of_dumping_every_dimension():
    dimensions = [
        {
            "dimension": f"维度{i}",
            "score": 4,
            "severity": "medium",
            "diagnosis": f"诊断{i}",
            "why_it_matters": f"影响{i}",
            "suggestion": f"建议{i}",
        }
        for i in range(12)
    ]
    dimensions[0]["severity"] = "high"
    dimensions[0]["score"] = 2
    dimensions[1]["severity"] = "high"
    dimensions[1]["score"] = 2

    analysis = BPAnalysis(
        overall_score=2.8,
        overall_judgment="项目有机会，但关键商业证据不足。",
        investor_first_reaction="投资人会先问客户是否真实买单。",
        send_readiness={
            "status": "revise_before_send",
            "reason": "客户和商业模式未证明。",
            "must_fix_before_send": ["客户付费证据", "单位经济模型"],
        },
        dimension_scores=dimensions,
        top_problems=[
            {
                "problem": "缺少客户付费证据",
                "severity": "high",
                "why_it_matters": "无法证明真实需求。",
                "source_pages": [4],
                "suggestion": "补充合同、订单或明确试点转化记录。",
            }
        ],
    )

    markdown = render_bp_analysis(analysis)

    assert markdown.index("先看结论") < markdown.index("关键问题怎么改")
    assert markdown.index("关键问题怎么改") < markdown.index("建议修改顺序")
    assert markdown.index("建议修改顺序") < markdown.index("投资人最可能追问")
    assert markdown.index("附：评分卡") < markdown.index("免责声明")
    assert "详细维度复盘" not in markdown
    assert "下一步补证据" not in markdown
    assert "项目问题和 BP 表达问题" not in markdown
    assert markdown.count("### 维度") < 12


def test_bp_report_keeps_evidence_actions_intact_and_limits_p0_items():
    analysis = BPAnalysis(
        overall_score=2.6,
        overall_judgment="方向有机会，但关键证据不足。",
        send_readiness={
            "status": "revise_before_send",
            "reason": "客户和单位经济证据不足。",
            "must_fix_before_send": [
                "补充至少 2-3 个已付费或正试点的机构客户信息（名称、使用场景、台数、合同金额或试点条件）及实际反馈数据"
            ],
        },
        top_problems=[
            {
                "problem": f"P0 问题 {index}",
                "severity": "high",
                "why_it_matters": "会影响投资人判断。",
                "source_pages": [index],
                "suggestion": f"补充第 {index} 类关键证据。",
            }
            for index in range(1, 7)
        ],
    )

    markdown = render_bp_analysis(analysis)

    assert "名称、使用场景、台数、合同金额或试点条件" in markdown
    assert "P0：使用场景" not in markdown
    assert "P0：台数" not in markdown
    assert markdown.count("### P0") == 4
    assert "| 第 1 天 |" not in markdown
    assert "| 第 7 天 |" not in markdown


def test_bp_report_explains_each_problem_once_with_specific_rewrite():
    analysis = BPAnalysis(
        overall_score=2.8,
        overall_judgment="项目方向有机会，但 BP 关键商业证据不足。",
        send_readiness={
            "status": "revise_before_send",
            "reason": "客户付费和单位经济尚未证明。",
        },
        dimension_scores=[
            {
                "dimension": "客户与付费方",
                "score": 2,
                "severity": "high",
                "diagnosis": "客户口径过宽。",
                "why_it_matters": "无法判断谁真实买单。",
                "suggestion": "把客户页改成使用者、决策者、付费方、预算来源和购买触发条件。",
                "example_revision": "示例表达：第一阶段只服务【具体客户类型】，由【付费方】为【明确结果】付费。",
            }
        ],
        top_problems=[
            {
                "problem": "客户与付费方不清楚",
                "severity": "high",
                "why_it_matters": "如果客户、决策者和预算来源不清楚，投资人无法判断商业化路径。",
                "source_pages": [3],
                "suggestion": "重写客户页，把使用者、决策者、付费方、预算来源和购买触发条件拆开。",
            }
        ],
        bp_revision_suggestions=[
            {
                "page_or_section": "客户页",
                "current_problem": "只写了企业客户，没有拆采购链路。",
                "suggested_revision": "改成客户画像、采购链路、预算来源和触发场景四块。",
                "example": "示例表达：第一阶段客户是【客户类型】，预算来自【预算科目】，购买触发是【具体事件】。",
            }
        ],
    )

    markdown = render_bp_analysis(analysis)

    assert markdown.count("客户与付费方不清楚") == 1
    assert "第3页" in markdown
    assert "使用者、决策者、付费方、预算来源和购买触发条件" in markdown
    assert "示例表达：第一阶段" in markdown
