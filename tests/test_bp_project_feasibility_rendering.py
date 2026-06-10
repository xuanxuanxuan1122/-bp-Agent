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

    assert "项目可行性" in markdown
    assert "hardware_agri" in markdown
    assert "田间效果假设" in markdown
    assert "真实地块" in markdown
    assert "20 个" not in markdown
    assert "至少 3 个" not in markdown
