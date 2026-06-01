from __future__ import annotations

from functools import lru_cache
from typing import Literal

from langgraph.graph import END, START, StateGraph
from sqlalchemy import desc

from app.agent.checkpoint import get_langgraph_checkpointer
from app.agent.skills import industry_expert as industry_expert_skill
from app.agent.state import AgentState
from app.observability import get_tracer
from app.schemas.industry_expert_schema import (
    IndustryAnalysisPlan,
    IndustryExpertAnswer,
    IndustryExpertQA,
    IndustryOpportunityAnalysis,
    IndustryQuestionUnderstanding,
    IndustryRiskAnalysis,
)
from app.schemas.industry_schema import IndustryJudgment, Opportunity, Risk
from app.storage.database import SessionLocal
from app.storage.models import Conversation, IndustryJudgment as IndustryJudgmentModel, Message
from app.utils.markdown_renderer import render_industry_expert_answer


def load_recent_context_node(state: AgentState) -> AgentState:
    if not state.get("conversation_id"):
        return {**state, "chat_messages": [], "errors": state.get("errors", [])}

    with SessionLocal() as db:
        conversation = db.get(Conversation, state["conversation_id"])
        if conversation is None or conversation.user_id != state["user_id"]:
            raise ValueError("Conversation not found.")
        conversation.status = "industry_judging"
        messages = (
            db.query(Message)
            .filter(Message.conversation_id == conversation.id, Message.user_id == state["user_id"])
            .order_by(desc(Message.created_at))
            .limit(12)
            .all()
        )
        db.commit()
        recent_messages = [
            {"role": message.role, "content": message.content or ""}
            for message in reversed(messages)
            if message.role in {"user", "assistant"}
        ]
        return {**state, "chat_messages": recent_messages, "errors": state.get("errors", [])}


def understand_question_node(state: AgentState) -> AgentState:
    with SessionLocal() as db:
        understanding = industry_expert_skill.understand_industry_question(
            user_message=state["user_message"],
            recent_messages=state.get("chat_messages", []),
            db=db,
            user_id=state["user_id"],
            conversation_id=state.get("conversation_id"),
        )
    subject_hint = (state.get("subject_hint") or "").strip()
    if subject_hint and subject_hint not in {"未明确", state["user_message"]}:
        understanding = understanding.model_copy(
            update={
                "target_subject": subject_hint,
                "should_ask_clarifying": False,
                "clarifying_question": "",
            }
        )
    return {
        **state,
        "question_type": understanding.question_type,
        "target_subject": understanding.target_subject,
        "user_focus": understanding.user_focus,
        "missing_info": understanding.missing_info,
        "assumptions": understanding.assumptions,
        "industry_understanding": understanding.model_dump(),
    }


def ask_clarifying_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    content = understanding.clarifying_question or "你想判断的是哪个行业、赛道或创业方向？"
    _set_conversation_status(state, "asking_missing_info")
    return {
        **state,
        "assistant_content": content,
        "markdown": content,
        "result": {
            "type": "industry_clarification",
            "understanding": understanding.model_dump(),
        },
    }


def plan_analysis_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    plan = _build_lightweight_plan(state["user_message"], understanding)
    return {**state, "analysis_plan": plan.model_dump()}


def opportunity_analysis_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    plan = IndustryAnalysisPlan.model_validate(state["analysis_plan"])
    opportunity_analysis = _build_lightweight_opportunity_analysis(understanding, plan)
    return {
        **state,
        "opportunity_notes": [item.model_dump() for item in opportunity_analysis.opportunities],
        "opportunity_analysis": opportunity_analysis.model_dump(),
    }


def risk_analysis_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    plan = IndustryAnalysisPlan.model_validate(state["analysis_plan"])
    opportunity_analysis = IndustryOpportunityAnalysis.model_validate(state["opportunity_analysis"])
    risk_analysis = _build_lightweight_risk_analysis(understanding, plan, opportunity_analysis)
    return {
        **state,
        "risk_notes": [item.model_dump() for item in risk_analysis.risks],
        "risk_analysis": risk_analysis.model_dump(),
    }


def answer_writer_node(state: AgentState) -> AgentState:
    answer = _enforce_target_subject(state, _write_answer(state))
    markdown = render_industry_expert_answer(answer)
    return {
        **state,
        "industry_expert_answer": answer.model_dump(),
        "assistant_content": markdown,
        "markdown": markdown,
    }


def qa_guard_node(state: AgentState) -> AgentState:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    answer = IndustryExpertAnswer.model_validate(state["industry_expert_answer"])
    try:
        with SessionLocal() as db:
            qa = industry_expert_skill.check_industry_answer(
                user_message=state["user_message"],
                understanding=understanding,
                answer=answer,
                db=db,
                user_id=state["user_id"],
                conversation_id=state.get("conversation_id"),
            )
    except Exception as exc:
        qa = IndustryExpertQA(
            passed=False,
            issues=[f"QA checker skipped: {exc}"],
            need_rewrite=False,
            rewrite_instruction="",
        )
    target_subject = _target_subject_from_state(state)
    if target_subject and not _answer_mentions_subject(answer, target_subject):
        qa = IndustryExpertQA(
            passed=False,
            issues=[
                *qa.issues,
                f"回答没有围绕具体对象“{target_subject}”，存在泛化成大行业的风险。",
            ],
            need_rewrite=True,
            rewrite_instruction=(
                f"请重写答案，必须围绕“{target_subject}”这个具体方向分析，"
                "不要泛化成 AI 行业、银发经济等更大的行业。"
            ),
        )
    return {**state, "qa_result": qa.model_dump(by_alias=True)}


def rewrite_answer_node(state: AgentState) -> AgentState:
    qa = IndustryExpertQA.model_validate(state["qa_result"])
    answer = _enforce_target_subject(state, _write_answer(state, rewrite_instruction=qa.rewrite_instruction))
    markdown = render_industry_expert_answer(answer)
    return {
        **state,
        "industry_expert_answer": answer.model_dump(),
        "assistant_content": markdown,
        "markdown": markdown,
    }


def save_judgment_node(state: AgentState) -> AgentState:
    answer = IndustryExpertAnswer.model_validate(state["industry_expert_answer"])
    markdown = state.get("markdown") or render_industry_expert_answer(answer)
    legacy = expert_answer_to_legacy_judgment(answer)
    payload = {
        "type": "industry_expert",
        "legacy": legacy.model_dump(),
        "understanding": state.get("industry_understanding"),
        "analysis_plan": state.get("analysis_plan"),
        "opportunity_analysis": state.get("opportunity_analysis"),
        "risk_analysis": state.get("risk_analysis"),
        "answer": answer.model_dump(),
        "_qa": state.get("qa_result"),
    }
    with SessionLocal() as db:
        model = IndustryJudgmentModel(
            user_id=state["user_id"],
            conversation_id=state.get("conversation_id"),
            industry=answer.industry,
            judgment_json=payload,
            judgment_markdown=markdown,
        )
        db.add(model)
        if state.get("conversation_id"):
            conversation = db.get(Conversation, state["conversation_id"])
            if conversation and conversation.user_id == state["user_id"]:
                conversation.status = "idle"
        db.commit()
        db.refresh(model)
        return {
            **state,
            "assistant_content": markdown,
            "markdown": markdown,
            "industry_judgment_id": model.id,
            "industry_judgment": legacy.model_dump(),
            "result": {
                "type": "industry_expert",
                "judgment_id": model.id,
                "judgment": legacy.model_dump(),
                "expert": payload,
            },
        }


def route_after_understanding(state: AgentState) -> Literal["ask_clarifying", "plan_analysis"]:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    target_missing = not understanding.target_subject or understanding.target_subject == "未明确"
    if understanding.should_ask_clarifying and target_missing:
        return "ask_clarifying"
    return "plan_analysis"


def route_after_qa(state: AgentState) -> Literal["rewrite_answer", "save_judgment"]:
    qa = IndustryExpertQA.model_validate(state.get("qa_result") or {})
    if qa.need_rewrite and qa.rewrite_instruction:
        return "rewrite_answer"
    return "save_judgment"


def expert_answer_to_legacy_judgment(answer: IndustryExpertAnswer) -> IndustryJudgment:
    return IndustryJudgment(
        industry=answer.industry,
        judgment_level=answer.judgment_level,
        confidence=answer.confidence,
        one_sentence=answer.one_sentence,
        opportunities=[
            Opportunity(point=item.point, explanation=item.explanation) for item in answer.opportunities
        ],
        risks=[Risk(risk=item.risk, explanation=item.explanation) for item in answer.risks],
        suitable_team=answer.suitable_team,
        validation_questions=answer.validation_questions,
        suggested_entry_point=answer.suggested_entry_point,
        final_suggestion=answer.final_suggestion,
    )


def _build_lightweight_plan(user_message: str, understanding: IndustryQuestionUnderstanding) -> IndustryAnalysisPlan:
    focus = understanding.user_focus or ["是否值得继续看", "从哪里切入", "下一步验证什么"]
    dimensions = ["需求真实性", "付费方清晰度", "商业化难度", "竞争强度", "早期切入点", "下一步验证"]
    if understanding.question_type == "business_model":
        dimensions = ["付费方清晰度", "定价与复购", "商业化难度", "销售路径", "下一步验证"]
    elif understanding.question_type == "competition_risk":
        dimensions = ["竞争强度", "替代方案", "差异化壁垒", "资源门槛", "下一步验证"]
    elif understanding.question_type == "entry_point":
        dimensions = ["目标客户聚焦", "早期切入点", "交付复杂度", "验证速度", "团队匹配度"]
    elif understanding.question_type == "validation":
        dimensions = ["关键假设", "需求验证", "付费验证", "渠道验证", "留存/复购验证"]
    return IndustryAnalysisPlan(
        target_subject=understanding.target_subject,
        core_question=user_message,
        analysis_dimensions=dimensions,
        assumptions=understanding.assumptions,
        output_focus=focus,
    )


def _build_lightweight_opportunity_analysis(
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
) -> IndustryOpportunityAnalysis:
    subject = understanding.target_subject
    return IndustryOpportunityAnalysis(
        opportunities=[
            {
                "point": "需求可能存在结构化表达和决策支持缺口",
                "explanation": f"{subject} 如果能把用户的高频、模糊问题转成明确行动建议，就有机会形成使用价值。",
                "implication": "第一版应避免做大而全平台，优先解决一个高频窄场景。",
            },
            {
                "point": "AI 可以降低初步分析和个性化反馈成本",
                "explanation": "如果输出足够具体，AI 能把原本依赖人工经验的初筛、诊断和建议流程产品化。",
                "implication": "产品差异化要落在专用框架、案例沉淀和可执行建议上。",
            },
            {
                "point": "早期可通过小样本真实用户快速验证",
                "explanation": "这类方向通常不需要一开始搭重平台，可以先用服务化方式验证用户是否愿意反复使用或付费。",
                "implication": "先验证需求强度和付费意愿，再扩展功能。",
            },
        ],
        suggested_entry_points=[
            f"围绕 {subject} 找一个最清晰的目标用户群",
            "先做诊断、建议或工作流辅助，而不是直接做完整平台",
            "用 10-20 个真实用户访谈验证痛点和付费意愿",
        ],
        early_validation_signals=[
            "用户愿意提供真实案例或数据让你分析",
            "用户愿意为一次具体诊断或结果付费",
            "用户在没有强提醒的情况下再次使用",
        ],
    )


def _build_lightweight_risk_analysis(
    understanding: IndustryQuestionUnderstanding,
    plan: IndustryAnalysisPlan,
    opportunity_analysis: IndustryOpportunityAnalysis,
) -> IndustryRiskAnalysis:
    subject = understanding.target_subject
    return IndustryRiskAnalysis(
        risks=[
            {
                "risk": "容易输出泛泛建议",
                "explanation": f"{subject} 如果只是复述通用方法论，用户很快会觉得和通用大模型没有差异。",
                "mitigation": "把回答绑定到具体场景、用户、付费行为和下一步动作。",
            },
            {
                "risk": "付费意愿不一定稳定",
                "explanation": "早期用户可能愿意试用，但不一定愿意持续付费，需要验证结果是否足够刚需。",
                "mitigation": "优先测试按次诊断、轻咨询包或订阅的真实转化。",
            },
            {
                "risk": "竞争门槛可能不在模型调用本身",
                "explanation": "如果只靠模型 API，壁垒较弱，真正壁垒可能来自行业框架、数据、案例和渠道。",
                "mitigation": "沉淀专用评估框架、真实案例库和可复用流程。",
            },
        ],
        red_flags=[
            "目标客户过宽，无法说明第一阶段先服务谁",
            "无法说清楚谁付费、为什么现在付费",
            "输出结果无法明显优于免费通用模型",
        ],
        uncertainty_notes=[
            "当前判断基于用户问题和通用创业分析框架，没有使用外部市场数据。",
            f"{subject} 的具体机会强弱仍取决于目标客户、场景和付费验证结果。",
        ],
    )


def _write_answer(state: AgentState, rewrite_instruction: str | None = None) -> IndustryExpertAnswer:
    understanding = IndustryQuestionUnderstanding.model_validate(state["industry_understanding"])
    plan = IndustryAnalysisPlan.model_validate(state["analysis_plan"])
    opportunity_analysis = IndustryOpportunityAnalysis.model_validate(state["opportunity_analysis"])
    risk_analysis = IndustryRiskAnalysis.model_validate(state["risk_analysis"])
    with SessionLocal() as db:
        return industry_expert_skill.write_industry_answer(
            user_message=state["user_message"],
            understanding=understanding,
            plan=plan,
            opportunity_analysis=opportunity_analysis,
            risk_analysis=risk_analysis,
            rewrite_instruction=rewrite_instruction,
            db=db,
            user_id=state["user_id"],
            conversation_id=state.get("conversation_id"),
        )


def _target_subject_from_state(state: AgentState) -> str:
    understanding = state.get("industry_understanding") or {}
    return (state.get("target_subject") or state.get("subject_hint") or understanding.get("target_subject") or "").strip()


def _answer_mentions_subject(answer: IndustryExpertAnswer, target_subject: str) -> bool:
    if not target_subject:
        return True
    text = " ".join(
        [
            answer.one_sentence,
            " ".join(answer.reasons),
            " ".join(item.point + item.explanation for item in answer.opportunities),
            " ".join(item.risk + item.explanation for item in answer.risks),
            answer.suggested_entry_point,
            answer.final_suggestion,
        ]
    )
    return target_subject in text


def _enforce_target_subject(state: AgentState, answer: IndustryExpertAnswer) -> IndustryExpertAnswer:
    target_subject = _target_subject_from_state(state)
    if target_subject and answer.industry != target_subject:
        return answer.model_copy(update={"industry": target_subject})
    return answer


def _set_conversation_status(state: AgentState, status: str) -> None:
    if not state.get("conversation_id"):
        return
    with SessionLocal() as db:
        conversation = db.get(Conversation, state["conversation_id"])
        if conversation and conversation.user_id == state["user_id"]:
            conversation.status = status
            db.commit()


@lru_cache
def build_industry_expert_graph():
    builder = StateGraph(AgentState)
    builder.add_node("load_recent_context", load_recent_context_node)
    builder.add_node("understand_question", understand_question_node)
    builder.add_node("ask_clarifying", ask_clarifying_node)
    builder.add_node("plan_analysis", plan_analysis_node)
    builder.add_node("opportunity_analysis", opportunity_analysis_node)
    builder.add_node("risk_analysis", risk_analysis_node)
    builder.add_node("answer_writer", answer_writer_node)
    builder.add_node("qa_guard", qa_guard_node)
    builder.add_node("rewrite_answer", rewrite_answer_node)
    builder.add_node("save_judgment", save_judgment_node)

    builder.add_edge(START, "load_recent_context")
    builder.add_edge("load_recent_context", "understand_question")
    builder.add_conditional_edges(
        "understand_question",
        route_after_understanding,
        {
            "ask_clarifying": "ask_clarifying",
            "plan_analysis": "plan_analysis",
        },
    )
    builder.add_edge("ask_clarifying", END)
    builder.add_edge("plan_analysis", "opportunity_analysis")
    builder.add_edge("opportunity_analysis", "risk_analysis")
    builder.add_edge("risk_analysis", "answer_writer")
    builder.add_edge("answer_writer", "qa_guard")
    builder.add_conditional_edges(
        "qa_guard",
        route_after_qa,
        {
            "rewrite_answer": "rewrite_answer",
            "save_judgment": "save_judgment",
        },
    )
    builder.add_edge("rewrite_answer", "save_judgment")
    builder.add_edge("save_judgment", END)
    return builder.compile(checkpointer=get_langgraph_checkpointer())


def run_industry_expert_graph(
    *,
    user_id: str,
    user_message: str,
    conversation_id: str | None = None,
    subject_hint: str | None = None,
) -> AgentState:
    graph = build_industry_expert_graph()
    initial_state: AgentState = {
        "user_id": user_id,
        "conversation_id": conversation_id,
        "user_message": user_message,
        "subject_hint": subject_hint,
        "errors": [],
    }
    thread_id = f"industry:{conversation_id or user_id}:{abs(hash(user_message))}"
    with get_tracer().graph(
        "industry_expert_graph",
        input_data={"conversation_id": conversation_id, "user_message": user_message},
        metadata={"user_id": user_id},
    ) as observation:
        result = graph.invoke(initial_state, config={"configurable": {"thread_id": thread_id}})
        observation.update(output=result)
        return result
