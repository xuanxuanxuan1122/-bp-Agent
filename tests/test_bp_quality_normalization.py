from app.agent.graphs.bp_graph import qa_checker_node
from app.agent.skills.bp_analyzer import normalize_bp_analysis_payload
from app.schemas.project_schema import ProjectProfile


def _profile(**kwargs):
    data = {
        "project_name": "极巡智能三轮车",
        "one_liner": "面向高端出行场景的智能三轮车",
        "industry": "智能出行硬件",
        "target_customers": ["高端短途出行用户"],
        "target_users": ["城市短途出行用户"],
        "pain_points": ["传统三轮车体验弱", "智能化不足"],
        "solution": "智能三轮车整车和服务体系",
        "product_form": "智能三轮车硬件",
        "core_features": ["智能驾驶辅助", "高端整车设计"],
        "business_model": "整车销售和渠道分销",
        "pricing": "",
        "competition": ["雅迪", "小牛"],
        "advantages": [],
        "team": "有制造和品牌经验",
        "current_progress": "已有样车和渠道规划",
        "financing_plan": "",
        "use_of_funds": "",
        "missing_info": [],
        "source_pages": {},
    }
    data.update(kwargs)
    return ProjectProfile(**data)


def test_normalization_enforces_fixed_dimensions_scores_and_feasibility_defaults():
    raw = {
        "overall_score": "7.5/5",
        "overall_judgment": "方向有机会，但 BP 证据不足。",
        "dimension_scores": [
            {
                "dimension": "市场机会",
                "score": 8,
                "severity": "critical",
                "diagnosis": "市场趋势有机会，但没有拆清楚真实切入市场。",
                "evidence": "第8-9页",
            }
        ],
        "top_problems": [
            {
                "problem": "融资计划缺失",
                "severity": "critical",
                "why_it_matters": "投资人无法判断资金用途和下一阶段里程碑。",
                "source_pages": "未提及",
                "suggestion": "补充融资金额、资金用途和里程碑。",
            }
        ],
        "project_feasibility": {},
    }

    analysis = normalize_bp_analysis_payload(raw, profile=_profile(), context_text="智能三轮车 BOM 量产 渠道 售后")

    assert analysis.overall_score == 3.8
    assert len(analysis.dimension_scores) == 12
    assert all(1 <= item.score <= 5 for item in analysis.dimension_scores)
    assert {item.dimension for item in analysis.dimension_scores} == {
        "一句话与项目定位",
        "需求真实性",
        "客户与付费方",
        "产品具体度",
        "痛点与解决方案匹配",
        "为什么现在与机会窗口",
        "商业模式与单位经济",
        "市场逻辑与市场规模口径",
        "竞争与替代方案",
        "壁垒真实性",
        "进展与验证证据",
        "团队、融资计划与 BP 叙事",
    }
    opportunity_dimension = next(item for item in analysis.dimension_scores if item.dimension == "为什么现在与机会窗口")
    assert opportunity_dimension.score == 4
    assert opportunity_dimension.severity == "high"
    assert analysis.project_feasibility.key_assumption
    assert analysis.project_feasibility.core_thesis
    assert analysis.project_feasibility.one_sentence_judgment
    assert analysis.project_feasibility.disconfirmation_tests
    assert analysis.send_readiness.status == "revise_before_send"
    assert "客户与付费方" in analysis.send_readiness.must_fix_before_send
    assert "商业模式与单位经济" in analysis.send_readiness.must_fix_before_send


def test_normalization_does_not_split_parenthetical_evidence_actions():
    raw = {
        "overall_score": 2.6,
        "overall_judgment": "关键证据不足。",
        "send_readiness": {
            "status": "revise_before_send",
            "must_fix_before_send": "补充至少 2-3 个已付费或正试点的机构客户信息（名称、使用场景、台数、合同金额或试点条件）及实际反馈数据；补充单位经济模型",
        },
    }

    analysis = normalize_bp_analysis_payload(raw, profile=_profile(), context_text="")

    assert analysis.send_readiness.must_fix_before_send == [
        "补充至少 2-3 个已付费或正试点的机构客户信息（名称、使用场景、台数、合同金额或试点条件）及实际反馈数据",
        "补充单位经济模型",
    ]


def test_bp_graph_rewrite_result_uses_same_normalizer(monkeypatch):
    class DummySession:
        def __enter__(self):
            return object()

        def __exit__(self, exc_type, exc, tb):
            return False

    calls = []

    def fake_check_output_quality(*args, **kwargs):
        calls.append(kwargs["output_json"])
        if len(calls) == 1:
            return {"pass": False, "issues": ["维度不完整"], "need_rewrite": True, "rewrite_instruction": "补齐维度"}
        return {"pass": True, "issues": [], "need_rewrite": False, "rewrite_instruction": ""}

    def fake_rewrite_structured_output(*args, **kwargs):
        return {
            "overall_score": 9,
            "overall_judgment": "重写后仍然需要归一化。",
            "dimension_scores": [{"dimension": "市场机会", "score": 9, "severity": "critical"}],
            "top_problems": [],
            "project_feasibility": {},
        }

    monkeypatch.setattr("app.agent.graphs.bp_graph.SessionLocal", lambda: DummySession())
    monkeypatch.setattr("app.agent.graphs.bp_graph.check_output_quality", fake_check_output_quality)
    monkeypatch.setattr("app.agent.graphs.bp_graph.rewrite_structured_output", fake_rewrite_structured_output)

    state = {
        "user_id": "user_a",
        "conversation_id": "conv_a",
        "current_file_id": "file_a",
        "project_profile": _profile().model_dump(),
        "parsed_pages": [{"page_number": 1, "text": "智能三轮车硬件"}],
        "markdown_context": "智能三轮车 BOM 量产 渠道 售后",
        "analysis_json": {
            "overall_score": 3,
            "overall_judgment": "原始结果。",
            "dimension_scores": [],
            "top_problems": [],
        },
        "errors": [],
    }

    result = qa_checker_node(state)
    analysis_json = result["analysis_json"]

    assert analysis_json["overall_score"] == 4.5
    assert len(analysis_json["dimension_scores"]) == 12
    opportunity_dimension = next(item for item in analysis_json["dimension_scores"] if item["dimension"] == "为什么现在与机会窗口")
    assert opportunity_dimension["score"] == 4.5
    assert opportunity_dimension["severity"] == "high"
    assert analysis_json["project_feasibility"]["key_assumption"]
    assert analysis_json["_qa"]["pass"] is True
    assert "bp_analyzer_rewritten_once" in result["errors"]
