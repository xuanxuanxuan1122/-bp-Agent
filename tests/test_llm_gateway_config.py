from app.llm.llm_gateway import LLMGateway


def test_industry_question_analyzer_disables_thinking():
    thinking, effort = LLMGateway._task_reasoning_config("industry_question_analyzer")

    assert thinking == {"type": "disabled"}
    assert effort is None


def test_industry_analysis_nodes_use_high_reasoning():
    for task_type in [
        "industry_analysis_planner",
        "industry_opportunity_agent",
        "industry_risk_agent",
        "industry_answer_writer",
    ]:
        thinking, effort = LLMGateway._task_reasoning_config(task_type)

        assert thinking == {"type": "enabled"}
        assert effort == "high"
