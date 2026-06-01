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
    opportunity_analysis: dict[str, Any] | None
    risk_analysis: dict[str, Any] | None
    industry_expert_answer: dict[str, Any] | None
    industry_judgment_id: str | None
    industry_judgment: dict[str, Any] | None
    qa_result: dict[str, Any] | None
    current_project_id: str | None
    current_file_id: str | None
    project_profile: dict[str, Any] | None
    parsed_pages: list[dict[str, Any]]
    latest_analysis: dict[str, Any] | None
    conversation_summary: str | None
    chat_messages: list[dict[str, str]]
    analysis_id: str | None
    analysis_json: dict[str, Any] | None
    markdown: str | None
    assistant_content: str | None
    result: dict[str, Any] | None
    user_message_id: str | None
    assistant_message_id: str | None
    conversation_summary_id: str | None
    errors: list[str]
