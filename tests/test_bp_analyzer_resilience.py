import pytest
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
    assert analysis.dimension_scores[0].score == 3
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


def test_bp_analysis_fallback_marks_analysis_failed(monkeypatch):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def failing_delay(*args, **kwargs):
        raise RuntimeError("broker unavailable")

    def failing_graph(analysis_id):
        raise RuntimeError("schema validation failed")

    monkeypatch.setattr("app.workers.tasks.run_bp_analysis_task.delay", failing_delay)
    monkeypatch.setattr("app.services.bp_analysis_service.run_bp_analysis_graph", failing_graph)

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

            with pytest.raises(RuntimeError):
                BPAnalysisService().enqueue_analysis(db, analysis_id=analysis.id)

            db.refresh(analysis)
            assert analysis.status == "failed"
            assert "schema validation failed" in analysis.error_message
    finally:
        Base.metadata.drop_all(bind=engine)
