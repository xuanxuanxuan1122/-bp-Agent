from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.skills.bp_analyzer import analyze_bp
from app.schemas.project_schema import ProjectProfile
from app.services.bp_analysis_service import BPAnalysisService
from app.storage.database import Base
from app.storage.models import BPAnalysis, Project


def test_bp_analyzer_normalizes_noisy_source_pages(monkeypatch):
    def fake_call_json(self, messages, task_type, **kwargs):
        return {
            "overall_score": "3.4/5",
            "overall_judgment": "BP 有基础，但商业模式和融资表达需要补。",
            "dimension_scores": [
                {
                    "dimension": "商业模式",
                    "score": "3",
                    "reason": "提到了收入方式，但缺少价格。",
                    "evidence": "第8页",
                }
            ],
            "top_problems": [
                {
                    "problem": "商业模式不够具体",
                    "severity": "高",
                    "why_it_matters": "投资人无法判断收入质量。",
                    "source_pages": ["全部页面"],
                    "suggestion": "补充收费对象、价格和回款路径。",
                },
                {
                    "problem": "融资表达缺少里程碑",
                    "severity": "medium",
                    "why_it_matters": "无法判断钱花到哪里。",
                    "source_pages": ["第15页", "16"],
                    "suggestion": "补充资金用途和 12 个月目标。",
                },
                {
                    "problem": "团队页缺少关键履历",
                    "severity": "low",
                    "why_it_matters": "团队匹配度证据不足。",
                    "source_pages": ["无"],
                    "suggestion": "补充核心成员经历。",
                },
            ],
            "bp_revision_suggestions": [
                {
                    "page_or_section": "商业模式页",
                    "current_problem": "只写了模式，没有写价格。",
                    "suggested_revision": "拆成收费对象、收费方式、价格假设。",
                    "example": "企业客户按年订阅，基础版 3 万/年。",
                }
            ],
            "founder_questions": "谁付费、为什么现在付费？",
            "next_actions": "补价格体系；补客户案例",
        }

    monkeypatch.setattr("app.agent.skills.bp_analyzer.LLMGateway.call_json", fake_call_json)

    analysis = analyze_bp(
        ProjectProfile(project_name="Demo", industry="AI", one_liner="AI BP 工具"),
        [{"page_number": 8, "possible_section": "business_model", "text": "商业模式：订阅收费"}],
        db=None,
        user_id="user_a",
    )

    assert analysis.overall_score == 3.4
    business_dimension = next(item for item in analysis.dimension_scores if item.dimension == "商业模式与单位经济")
    assert business_dimension.score == 3
    assert analysis.top_problems[0].source_pages == []
    assert analysis.top_problems[1].source_pages == [15, 16]
    assert analysis.top_problems[2].source_pages == []
    assert analysis.project_feasibility.project_type
    assert analysis.project_feasibility.disconfirmation_tests
    joined_tests = "\n".join(item.validation_method for item in analysis.project_feasibility.disconfirmation_tests)
    assert "20 个" not in joined_tests
    assert "至少 3 个" not in joined_tests
    assert analysis.founder_questions == ["谁付费", "为什么现在付费？"]
    assert analysis.next_actions == ["补价格体系", "补客户案例"]


def test_bp_analyzer_normalizes_investor_diagnosis_fields(monkeypatch):
    def fake_call_json(self, messages, task_type, **kwargs):
        return {
            "overall_score": "3.2",
            "overall_judgment": "项目有真实场景，但客户付费和单位经济证据不足。",
            "one_sentence_judgment": "建议先修改 P0 问题，再做熟人试投递。",
            "investor_first_reaction": "投资人会先问清楚谁付费、为什么现在付费。",
            "send_readiness": {
                "status": "revise_before_send",
                "reason": "客户和商业模式没有被充分证明。",
                "must_fix_before_send": ["补清楚付费方", "补单位经济模型"],
            },
            "dimension_scores": [
                {
                    "dimension": "客户与付费方",
                    "score": "2/5",
                    "weight": "0.12",
                    "severity": "high",
                    "diagnosis": "BP 提到企业客户，但没有拆使用者、决策者和预算来源。",
                    "evidence_pages": "第3页, 第6页",
                    "bp_evidence": {
                        "page": "第3页",
                        "quote": "面向企业客户提供智能服务",
                        "interpretation": "客户口径过宽，无法判断真实购买链路。",
                    },
                    "sub_checks": [
                        {"name": "目标客户", "status": "unclear", "comment": "只写了企业客户。"},
                        {"name": "付费方", "status": "missing", "comment": "未说明谁付费。"},
                    ],
                    "why_it_matters": "投资人无法判断商业化路径。",
                    "suggestion": "补充首批客户画像、预算来源和购买触发条件。",
                    "example_revision": "第一阶段服务年营收 5000 万以上的制造企业销售负责人。",
                }
            ],
            "top_problems": [
                {
                    "problem": "客户与付费方不清楚",
                    "severity": "high",
                    "why_it_matters": "会直接影响商业化判断。",
                    "source_pages": "第3-4页",
                    "suggestion": "重写客户页，拆分使用者、决策者和付费方。",
                }
            ],
            "investor_questions": [
                {
                    "question": "谁是第一批愿意付费的客户？",
                    "why_investor_asks": "BP 没有证明付费路径。",
                    "related_pages": "第3页",
                    "how_to_prepare": "准备 3 个目标客户画像和访谈证据。",
                }
            ],
            "revision_roadmap": [
                {
                    "step": "1",
                    "priority": "P0",
                    "target": "重写客户与付费方",
                    "reason": "当前无法判断商业化路径。",
                    "expected_output": "客户画像、购买链路和预算来源。",
                }
            ],
            "missing_information": "预算来源；购买决策链",
            "data_quality_issues": ["市场规模缺少来源和统计口径"],
            "founder_questions": [],
            "next_actions": [],
        }

    monkeypatch.setattr("app.agent.skills.bp_analyzer.LLMGateway.call_json", fake_call_json)

    analysis = analyze_bp(
        ProjectProfile(project_name="Demo", industry="AI", one_liner="AI 销售助手"),
        [{"page_number": 3, "text": "面向企业客户提供智能服务"}],
        db=None,
        user_id="user_a",
    )

    assert analysis.one_sentence_judgment == "建议先修改 P0 问题，再做熟人试投递。"
    assert analysis.send_readiness.status == "revise_before_send"
    assert analysis.send_readiness.must_fix_before_send == ["补清楚付费方", "补单位经济模型"]
    customer_dimension = next(item for item in analysis.dimension_scores if item.dimension == "客户与付费方")
    assert customer_dimension.evidence_pages == [3, 6]
    assert customer_dimension.bp_evidence[0].page == 3
    assert customer_dimension.sub_checks[1].status == "missing"
    assert analysis.top_problems[0].source_pages == [3, 4]
    assert analysis.investor_questions[0].related_pages == [3]
    assert analysis.revision_roadmap[0].priority == "P0"
    assert analysis.missing_information == ["预算来源", "购买决策链"]
    assert analysis.data_quality_issues == ["市场规模缺少来源和统计口径"]


def test_bp_analysis_fallback_runs_in_local_background_without_blocking(monkeypatch):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def failing_delay(*args, **kwargs):
        raise RuntimeError("broker unavailable")

    started_locally: list[str] = []

    def fake_start_local(self, analysis_id):
        started_locally.append(analysis_id)
        return "local-thread-test"

    monkeypatch.setattr("app.workers.tasks.run_bp_analysis_task.delay", failing_delay)
    monkeypatch.setattr("app.services.bp_analysis_service.BPAnalysisService._start_local_analysis_thread", fake_start_local)

    try:
        with TestingSessionLocal() as db:
            project = Project(user_id="user_a", project_name="Demo", profile={}, source_file_id="file_1")
            db.add(project)
            db.commit()
            db.refresh(project)
            analysis = BPAnalysis(user_id="user_a", project_id=project.id, file_id="file_1", status="pending")
            db.add(analysis)
            db.commit()
            db.refresh(analysis)

            task_id = BPAnalysisService().enqueue_analysis(db, analysis_id=analysis.id)

            db.refresh(analysis)
            assert task_id == "local-thread-test"
            assert analysis.celery_task_id == "local-thread-test"
            assert analysis.status == "pending"
            assert analysis.error_message is None
            assert started_locally == [analysis.id]
    finally:
        Base.metadata.drop_all(bind=engine)
