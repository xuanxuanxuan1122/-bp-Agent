from __future__ import annotations

from decimal import Decimal
from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from app.agent.checkpoint import get_langgraph_checkpointer
from app.agent.skills.bp_analyzer import analyze_bp, normalize_bp_analysis_payload
from app.agent.skills.bp_project_extractor import extract_project_profile
from app.agent.skills.qa_checker import check_output_quality, rewrite_structured_output
from app.agent.state import AgentState
from app.observability import get_tracer
from app.schemas.project_schema import ProjectProfile
from app.services.file_parse_service import FileParseService
from app.storage.database import SessionLocal
from app.storage.models import BPAnalysis as BPAnalysisModel
from app.storage.models import Conversation, FileAsset, Project
from app.utils.markdown_renderer import render_bp_analysis


def load_analysis_context(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        analysis = db.get(BPAnalysisModel, state["analysis_id"])
        if analysis is None:
            raise ValueError("Analysis not found.")
        project = db.get(Project, analysis.project_id)
        if project is None or project.user_id != analysis.user_id:
            raise ValueError("Project not found.")
        file_asset = db.get(FileAsset, analysis.file_id) if analysis.file_id else None
        if file_asset is None or file_asset.user_id != analysis.user_id:
            raise ValueError("Parsed BP file is missing.")
        analysis.status = "running"
        db.commit()
        return {
            **state,
            "user_id": analysis.user_id,
            "conversation_id": project.conversation_id or "",
            "current_project_id": project.id,
            "current_file_id": file_asset.id,
            "project_profile": project.profile,
            "parsed_pages": file_asset.parsed_json.get("pages", []) if file_asset.parsed_json else [],
            "markdown_context": _usable_markdown(file_asset.parsed_json),
        }


def parse_file_node(state: AgentState) -> AgentState:
    if state.get("parsed_pages"):
        return state
    with SessionLocal() as db:
        parser = FileParseService()
        file_asset = parser.parse_file(db, file_id=state["current_file_id"], user_id=state["user_id"])
        if file_asset.parse_status != "success" or not file_asset.parsed_json:
            raise ValueError(file_asset.error_message or "File parse failed.")
        return {**state, "parsed_pages": file_asset.parsed_json.get("pages", [])}


def project_extract_node(state: AgentState) -> AgentState:
    if state.get("project_profile"):
        return state
    with SessionLocal() as db:
        file_asset = db.get(FileAsset, state["current_file_id"])
        if file_asset is None or file_asset.user_id != state["user_id"] or not file_asset.parsed_json:
            raise ValueError("Parsed BP file is missing.")
        profile = extract_project_profile(
            file_asset.parsed_json.get("pages", []),
            file_name=file_asset.original_name or file_asset.id,
            db=db,
            user_id=state["user_id"],
            conversation_id=file_asset.conversation_id,
            markdown_context=_usable_markdown(file_asset.parsed_json),
        )
        project = db.get(Project, state["current_project_id"])
        if project is None or project.user_id != state["user_id"]:
            raise ValueError("Project not found.")
        project.project_name = profile.project_name
        project.industry = profile.industry
        project.one_liner = profile.one_liner
        project.profile = profile.model_dump()
        db.commit()
        return {**state, "project_profile": profile.model_dump()}


def analyze_bp_node(state: AgentState) -> AgentState:
    profile = ProjectProfile.model_validate(state.get("project_profile") or {})
    with SessionLocal() as db:
        parsed = analyze_bp(
            profile,
            state.get("parsed_pages", []),
            db=db,
            user_id=state["user_id"],
            conversation_id=state.get("conversation_id") or None,
            markdown_context=state.get("markdown_context"),
        )
    return {**state, "analysis_json": parsed.model_dump()}


def qa_checker_node(state: AgentState) -> AgentState:
    analysis_json = state.get("analysis_json") or {}
    source_context = {
        "project_profile": state.get("project_profile"),
        "file_id": state.get("current_file_id"),
        "page_count": len(state.get("parsed_pages", [])),
    }
    try:
        with SessionLocal() as db:
            qa = check_output_quality(
                task_name="bp_analyzer",
                source_context=source_context,
                output_json=analysis_json,
                db=db,
                user_id=state["user_id"],
                conversation_id=state.get("conversation_id") or None,
            )
            if qa.get("need_rewrite"):
                from app.schemas.bp_analysis_schema import BPAnalysis

                rewritten = rewrite_structured_output(
                    task_name="bp_analyzer",
                    source_context=source_context,
                    output_json=analysis_json,
                    rewrite_instruction=qa.get("rewrite_instruction") or "修复 QA 指出的问题。",
                    output_format=BPAnalysis.model_json_schema(),
                    db=db,
                    user_id=state["user_id"],
                    conversation_id=state.get("conversation_id") or None,
                )
                rewritten_model = normalize_bp_analysis_payload(
                    rewritten,
                    profile=ProjectProfile.model_validate(state.get("project_profile") or {}),
                    context_text=state.get("markdown_context") or "",
                )
                second_qa = check_output_quality(
                    task_name="bp_analyzer",
                    source_context=source_context,
                    output_json=rewritten_model.model_dump(),
                    db=db,
                    user_id=state["user_id"],
                    conversation_id=state.get("conversation_id") or None,
                )
                return {
                    **state,
                    "analysis_json": {**rewritten_model.model_dump(), "_qa": second_qa},
                    "errors": [*state.get("errors", []), "bp_analyzer_rewritten_once"],
                }
    except Exception as exc:
        qa = {
            "pass": False,
            "issues": [f"QA checker skipped: {exc}"],
            "need_rewrite": False,
            "rewrite_instruction": "",
        }
    return {**state, "analysis_json": {**analysis_json, "_qa": qa}}


def render_report_node(state: AgentState) -> AgentState:
    raw = dict(state.get("analysis_json") or {})
    qa = raw.pop("_qa", None)
    profile = ProjectProfile.model_validate(state.get("project_profile") or {})
    parsed = normalize_bp_analysis_payload(raw, profile=profile, context_text=state.get("markdown_context") or "")
    markdown = render_bp_analysis(parsed, profile, qa_result=qa)
    normalized_json = parsed.model_dump()
    if qa is not None:
        normalized_json["_qa"] = qa
    return {**state, "analysis_json": normalized_json, "markdown": markdown}


def save_analysis_node(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        analysis = db.get(BPAnalysisModel, state["analysis_id"])
        if analysis is None or analysis.user_id != state["user_id"]:
            raise ValueError("Analysis not found.")
        analysis_json = state.get("analysis_json") or {}
        analysis.status = "success"
        analysis.analysis_json = analysis_json
        analysis.analysis_markdown = state.get("markdown")
        analysis.error_message = None
        score = analysis_json.get("overall_score")
        analysis.overall_score = Decimal(str(score)) if score is not None else None

        conversation_id = state.get("conversation_id")
        if conversation_id:
            conversation = db.get(Conversation, conversation_id)
            if conversation and conversation.user_id == state["user_id"]:
                conversation.status = "bp_analysis_ready"
        db.commit()
    return state


@lru_cache
def build_bp_graph():
    builder = StateGraph(AgentState)
    builder.add_node("load_context", load_analysis_context)
    builder.add_node("parse_file", parse_file_node)
    builder.add_node("extract_project", project_extract_node)
    builder.add_node("analyze_bp", analyze_bp_node)
    builder.add_node("qa_checker", qa_checker_node)
    builder.add_node("render_report", render_report_node)
    builder.add_node("save_analysis", save_analysis_node)

    builder.add_edge(START, "load_context")
    builder.add_edge("load_context", "parse_file")
    builder.add_edge("parse_file", "extract_project")
    builder.add_edge("extract_project", "analyze_bp")
    builder.add_edge("analyze_bp", "qa_checker")
    builder.add_edge("qa_checker", "render_report")
    builder.add_edge("render_report", "save_analysis")
    builder.add_edge("save_analysis", END)
    return builder.compile(checkpointer=get_langgraph_checkpointer())


def run_bp_analysis_graph(analysis_id: str) -> AgentState:
    graph = build_bp_graph()
    initial_state: AgentState = {"analysis_id": analysis_id, "errors": []}
    with get_tracer().graph(
        "bp_analysis_graph",
        input_data={"analysis_id": analysis_id},
        metadata={},
    ) as observation:
        result = graph.invoke(
            initial_state,
            config={"configurable": {"thread_id": analysis_id}},
        )
        observation.update(output=result)
        return result


def mark_analysis_failed(analysis_id: str, error: str) -> None:
    with SessionLocal() as db:
        analysis = db.get(BPAnalysisModel, analysis_id)
        if analysis is None:
            return
        analysis.status = "failed"
        analysis.error_message = error
        project = db.get(Project, analysis.project_id)
        if project and project.conversation_id:
            conversation = db.get(Conversation, project.conversation_id)
            if conversation and conversation.user_id == analysis.user_id:
                conversation.status = "project_profile_ready"
        db.commit()


def _usable_markdown(parsed_json: dict | None) -> str | None:
    if not parsed_json or parsed_json.get("markdown_parse_status") != "success":
        return None
    return parsed_json.get("full_markdown") or None
