from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    user_id: str
    conversation_id: str
    user_message: str
    intent: dict[str, Any]
    route: str
    question_type: str | None
    subject_hint: str | None
    target_subject: str | None
    user_focus: list[str]
    missing_info: list[str]
    assumptions: list[str]
    industry_understanding: dict[str, Any] | None
    analysis_plan: dict[str, Any] | None
    decision_mode: dict[str, Any] | None
    expert_execution_mode: str | None
    answer_strategy: dict[str, Any] | None
    method_cards: list[dict[str, Any]]
    expert_nodes_required: list[str]
    expert_nodes_used: list[str]
    expert_node_sources: dict[str, str]
    required_output_fields: list[str]
    qa_requirements: list[str]
    customer_analysis: dict[str, Any] | None
    business_model_analysis: dict[str, Any] | None
    risk_disconfirmation_analysis: dict[str, Any] | None
    investor_synthesis: dict[str, Any] | None
    opportunity_analysis: dict[str, Any] | None
    risk_analysis: dict[str, Any] | None
    evidence_summary: dict[str, Any] | None
    industry_expert_answer: dict[str, Any] | None
    industry_judgment_id: str | None
    industry_judgment: dict[str, Any] | None
    qa_result: dict[str, Any] | None
    current_project_id: str | None
    current_file_id: str | None
    project_profile: dict[str, Any] | None
    parsed_pages: list[dict[str, Any]]
    markdown_context: str | None
    latest_analysis: dict[str, Any] | None
    latest_analysis_model: Any | None
    user_profile: dict[str, Any] | None
    conversation_context: dict[str, Any] | None
    conversation_summary: str | None
    chat_messages: list[dict[str, str]]
    router_decision: dict[str, Any] | None
    answer_mode: str | None
    answer_level: str | None
    force_deep_analysis: bool
    boundary_reason: str | None
    sub_agent_state: dict[str, Any] | None
    analysis_id: str | None
    analysis_json: dict[str, Any] | None
    markdown: str | None
    assistant_content: str | None
    result: dict[str, Any] | None
    user_message_id: str | None
    assistant_message_id: str | None
    conversation_summary_id: str | None
    errors: list[str]
