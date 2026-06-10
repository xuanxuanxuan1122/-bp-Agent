from __future__ import annotations

import time
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from sqlalchemy.orm import Session

from app.agent.context import ChatContextBuilder, ConversationMemory
from app.agent.graphs import chat_graph
from app.agent.graphs import industry_expert_graph as industry_graph
from app.agent.graphs.chat_graph import (
    CHAT_COMPACT_AFTER_MESSAGES,
    MAX_CHAT_HISTORY_MESSAGES,
    run_chat_graph,
)
from app.agent.prompt_loader import load_prompt
from app.agent.skills import industry_expert as industry_expert_skill
from app.agent.streaming import StreamEvent, StreamEventType
from app.agent.state import AgentState
from app.llm.llm_gateway import LLMGateway
from app.schemas.conversation_schema import MessageCreate
from app.schemas.industry_expert_schema import (
    IndustryAnalysisPlan,
    IndustryAnswerStrategy,
    IndustryExpertAnswer,
    IndustryExpertQA,
    IndustryOpportunityAnalysis,
    IndustryQuestionUnderstanding,
    IndustryRiskAnalysis,
)
from app.services.conversation_context_service import ConversationContextService
from app.services.user_profile_service import UserProfileService
from app.storage.database import SessionLocal
from app.storage.models import Conversation, Message


class ChatAgentService:
    _STREAM_CHUNK_SIZE = 18
    _STREAM_CHUNK_DELAY_SECONDS = 0.025
    _THINKING_MESSAGES = (
        "正在理解你的问题...",
        "正在判断是否需要进入深度分析...",
        "正在拆解客户、付费、GTM 和风险...",
        "正在组织回答，开始流式输出...",
    )

    def handle_message(
        self,
        db: Session,
        *,
        conversation_id: str,
        user_id: str,
        payload: MessageCreate,
    ) -> tuple[Conversation, Message, Message, dict | None]:
        conversation = db.get(Conversation, conversation_id)
        if conversation is None or conversation.user_id != user_id:
            raise ValueError("Conversation not found.")

        graph_state = run_chat_graph(
            user_id=user_id,
            conversation_id=conversation_id,
            user_message=payload.content,
        )
        conversation = db.get(Conversation, conversation_id)
        user_message = db.get(Message, graph_state.get("user_message_id"))
        assistant_message = db.get(Message, graph_state.get("assistant_message_id"))
        if (
            conversation is None
            or conversation.user_id != user_id
            or user_message is None
            or assistant_message is None
            or user_message.user_id != user_id
            or assistant_message.user_id != user_id
        ):
            raise ValueError("Chat graph did not save messages.")
        db.refresh(conversation)
        return conversation, user_message, assistant_message, graph_state.get("result")

    def stream_message(
        self,
        *,
        conversation_id: str,
        user_id: str,
        content: str,
        db: Session | None = None,
    ) -> Generator[str, None, None]:
        yield self._event(
            StreamEventType.AGENT_START,
            {"conversation_id": conversation_id, "message": self._THINKING_MESSAGES[0]},
        )

        try:
            with self._session_scope(db) as session:
                state = self._load_stream_context(
                    session,
                    conversation_id=conversation_id,
                    user_id=user_id,
                    content=content,
                )

            yield self._event(StreamEventType.AGENT_THINKING, {"message": self._THINKING_MESSAGES[0]})
            state = chat_graph.route_chat_node(state)
            decision = chat_graph._decision_from_state_or_fallback(state)

            yield self._event(
                StreamEventType.CONTEXT_LOADED,
                {"route": decision.route, "conversation_id": conversation_id},
            )

            if decision.route == "industry_expert":
                yield self._event(StreamEventType.AGENT_THINKING, {"message": self._THINKING_MESSAGES[2]})
                graph_state = yield from self._stream_industry_expert_response(state, db=db)
            elif decision.route == "platform_help":
                graph_state = chat_graph.platform_help_node(state)
                yield from self._stream_static_content(graph_state["assistant_content"])
            elif decision.route == "boundary_response":
                graph_state = chat_graph.boundary_response_node(state)
                yield from self._stream_static_content(graph_state["assistant_content"])
            elif decision.route == "clarification":
                graph_state = chat_graph.clarification_response_node(state)
                yield from self._stream_static_content(graph_state["assistant_content"])
            else:
                yield self._event(StreamEventType.AGENT_THINKING, {"message": self._THINKING_MESSAGES[3]})
                graph_state = yield from self._stream_general_chat_response(state, db=db)

            graph_state = self._save_streamed_chat_messages(graph_state, db=db)

            yield self._event(
                StreamEventType.MESSAGE_SAVED,
                {
                    "user_message_id": graph_state.get("user_message_id"),
                    "assistant_message_id": graph_state.get("assistant_message_id"),
                    "conversation_summary_id": graph_state.get("conversation_summary_id"),
                    "result": graph_state.get("result"),
                },
            )
            yield self._event(
                StreamEventType.AGENT_FINISH,
                {"conversation_id": conversation_id, "result": graph_state.get("result")},
            )
        except Exception as exc:
            yield self._event(StreamEventType.ERROR, {"message": self._safe_stream_error_message(exc)})

    def _stream_general_chat_response(
        self,
        state: AgentState,
        *,
        db: Session | None,
    ) -> Generator[str, None, AgentState]:
        messages = ChatContextBuilder(max_history_messages=MAX_CHAT_HISTORY_MESSAGES).build_messages(
            system_prompt=load_prompt("chat_agent"),
            user_message=state["user_message"],
            summary=state.get("conversation_summary"),
            recent_messages=state.get("chat_messages", []),
            user_profile=state.get("user_profile"),
            conversation_context=state.get("conversation_context"),
        )
        chunks: list[str] = []
        with self._session_scope(db) as session:
            for chunk in LLMGateway().stream_text(
                messages,
                "chat_agent",
                db=session,
                user_id=state["user_id"],
                conversation_id=state["conversation_id"],
            ):
                chunks.append(chunk)
                yield self._event(StreamEventType.LLM_CHUNK, {"content": chunk})

        assistant_content = "".join(chunks).strip()
        if not assistant_content:
            raise ValueError("DeepSeek stream returned an empty assistant message.")
        return {
            **state,
            "assistant_content": assistant_content,
            "result": {
                "type": "general_startup_chat",
                "route": state.get("router_decision"),
            },
        }

    def _stream_industry_expert_response(
        self,
        state: AgentState,
        *,
        db: Session | None,
    ) -> Generator[str, None, AgentState]:
        decision = chat_graph._decision_from_state_or_fallback(state)
        expert_state, rewrite_instruction = self._prepare_industry_expert_state(state, subject_hint=decision.target_subject)

        if expert_state.get("assistant_content") and not expert_state.get("industry_expert_answer"):
            content = str(expert_state.get("assistant_content") or "")
            yield from self._stream_static_content(content)
            return {
                **state,
                "assistant_content": content,
                "markdown": content,
                "sub_agent_state": {
                    "result": expert_state.get("result"),
                    "industry_understanding": expert_state.get("industry_understanding"),
                    "analysis_plan": expert_state.get("analysis_plan"),
                },
                "result": {
                    "type": "clarification",
                    "route": decision.model_dump(),
                    "expert": expert_state.get("result"),
                },
            }

        understanding = IndustryQuestionUnderstanding.model_validate(expert_state["industry_understanding"])
        plan = IndustryAnalysisPlan.model_validate(expert_state["analysis_plan"])
        strategy = IndustryAnswerStrategy.model_validate(expert_state["answer_strategy"])
        opportunity_analysis = IndustryOpportunityAnalysis.model_validate(expert_state["opportunity_analysis"])
        risk_analysis = IndustryRiskAnalysis.model_validate(expert_state["risk_analysis"])
        answer = IndustryExpertAnswer.model_validate(expert_state["industry_expert_answer"])

        chunks: list[str] = []
        with self._session_scope(db) as session:
            for chunk in industry_expert_skill.stream_dynamic_industry_answer(
                user_message=expert_state["user_message"],
                understanding=understanding,
                plan=plan,
                answer_strategy=strategy,
                opportunity_analysis=opportunity_analysis,
                risk_analysis=risk_analysis,
                structured_answer=answer,
                evidence_summary=expert_state.get("evidence_summary"),
                method_cards=expert_state.get("method_cards"),
                decision_mode=expert_state.get("decision_mode"),
                customer_analysis=expert_state.get("customer_analysis"),
                business_model_analysis=expert_state.get("business_model_analysis"),
                risk_disconfirmation_analysis=expert_state.get("risk_disconfirmation_analysis"),
                investor_synthesis=expert_state.get("investor_synthesis"),
                recent_messages=expert_state.get("chat_messages", []),
                rewrite_instruction=rewrite_instruction,
                db=session,
                user_id=expert_state["user_id"],
                conversation_id=expert_state.get("conversation_id"),
            ):
                chunks.append(chunk)
                yield self._event(StreamEventType.LLM_CHUNK, {"content": chunk})

        markdown = "".join(chunks).strip()
        if not markdown:
            raise ValueError("DeepSeek stream returned an empty industry answer.")
        markdown = chat_graph._append_deep_analysis_cta_if_needed(markdown, decision)
        cta = ""
        if decision.should_suggest_deep_analysis and "继续做深度分析" in markdown:
            base_without_cta = "".join(chunks).strip()
            cta = markdown[len(base_without_cta) :]
        if cta:
            yield from self._stream_static_content(cta)

        expert_state = {
            **expert_state,
            "assistant_content": markdown,
            "markdown": markdown,
        }
        expert_state = industry_graph.save_judgment_node(expert_state)
        expert_result = expert_state.get("result") or {}
        return {
            **state,
            "assistant_content": markdown,
            "markdown": markdown,
            "industry_judgment_id": expert_state.get("industry_judgment_id"),
            "industry_judgment": expert_state.get("industry_judgment"),
            "qa_result": expert_state.get("qa_result"),
            "sub_agent_state": {
                "result": expert_result,
                "industry_understanding": expert_state.get("industry_understanding"),
                "analysis_plan": expert_state.get("analysis_plan"),
            },
            "result": {
                "type": "industry_expert",
                "route": decision.model_dump(),
                "judgment_id": expert_state.get("industry_judgment_id"),
                "judgment": expert_state.get("industry_judgment"),
                "expert": expert_result.get("expert"),
                "_qa": expert_state.get("qa_result"),
                "answer_level": decision.answer_level,
                "should_suggest_deep_analysis": decision.should_suggest_deep_analysis,
            },
        }

    def _prepare_industry_expert_state(
        self,
        state: AgentState,
        *,
        subject_hint: str | None,
    ) -> tuple[AgentState, str | None]:
        decision = chat_graph._decision_from_state_or_fallback(state)
        expert_state: AgentState = {
            "user_id": state["user_id"],
            "conversation_id": state["conversation_id"],
            "user_message": state["user_message"],
            "subject_hint": subject_hint or state.get("target_subject"),
            "answer_level": decision.answer_level,
            "answer_mode": decision.answer_mode,
            "force_deep_analysis": decision.answer_level == "industry_deep",
            "errors": [],
        }
        expert_state = industry_graph.load_recent_context_node(expert_state)
        expert_state = industry_graph.understand_question_node(expert_state)
        if industry_graph.route_after_understanding(expert_state) == "ask_clarifying":
            return industry_graph.ask_clarifying_node(expert_state), None

        expert_state = industry_graph.plan_analysis_node(expert_state)
        expert_state = industry_graph.answer_strategy_node(expert_state)
        expert_state = industry_graph.decision_mode_selector_node(expert_state)
        expert_state = industry_graph.method_card_selector_node(expert_state)
        expert_state = industry_graph.customer_agent_node(expert_state)
        expert_state = industry_graph.business_model_agent_node(expert_state)
        expert_state = industry_graph.risk_agent_node(expert_state)
        expert_state = industry_graph.investor_synthesis_node(expert_state)
        expert_state = industry_graph.opportunity_analysis_node(expert_state)
        expert_state = industry_graph.risk_analysis_node(expert_state)
        expert_state = industry_graph.evidence_search_node(expert_state)

        answer = industry_graph._enforce_target_subject(expert_state, industry_graph._write_answer(expert_state))
        expert_state = {**expert_state, "industry_expert_answer": answer.model_dump()}
        expert_state = industry_graph.qa_guard_node(expert_state)

        rewrite_instruction = None
        if industry_graph.route_after_qa(expert_state) == "rewrite_answer":
            qa = IndustryExpertQA.model_validate(expert_state["qa_result"])
            rewrite_instruction = qa.rewrite_instruction
            answer = industry_graph._enforce_target_subject(
                expert_state,
                industry_graph._write_answer(expert_state, rewrite_instruction=rewrite_instruction),
            )
            expert_state = {**expert_state, "industry_expert_answer": answer.model_dump()}
        return expert_state, rewrite_instruction

    def _load_stream_context(
        self,
        db: Session,
        *,
        conversation_id: str,
        user_id: str,
        content: str,
    ) -> AgentState:
        conversation = db.get(Conversation, conversation_id)
        if conversation is None or conversation.user_id != user_id:
            raise ValueError("Conversation not found.")

        context = ConversationMemory(recent_message_limit=MAX_CHAT_HISTORY_MESSAGES).load_context(
            db,
            conversation_id=conversation.id,
            user_id=user_id,
        )
        user_profile = UserProfileService().get_or_create(db, user_id=user_id)
        conversation_context = ConversationContextService().get_or_create(
            db,
            user_id=user_id,
            conversation_id=conversation.id,
        )
        db.commit()
        return {
            "user_id": user_id,
            "conversation_id": conversation_id,
            "user_message": content,
            "chat_messages": context.recent_messages,
            "conversation_summary": context.summary,
            "user_profile": chat_graph._profile_payload(user_profile),
            "conversation_context": chat_graph._conversation_context_payload(conversation_context),
            "errors": [],
        }

    def _save_streamed_chat_messages(self, state: AgentState, *, db: Session | None) -> AgentState:
        with self._session_scope(db) as session:
            conversation = session.get(Conversation, state["conversation_id"])
            if conversation is None or conversation.user_id != state["user_id"]:
                raise ValueError("Conversation not found.")

            user_message = Message(
                conversation_id=state["conversation_id"],
                user_id=state["user_id"],
                role="user",
                content=state["user_message"],
                message_type="text",
            )
            session.add(user_message)
            session.flush()

            assistant_message = Message(
                conversation_id=state["conversation_id"],
                user_id=state["user_id"],
                role="assistant",
                content=state.get("assistant_content") or "",
                message_type="text",
                meta={
                    "agent": "chat_router",
                    "route": state.get("router_decision"),
                    "result": state.get("result"),
                    "errors": state.get("errors", []),
                    "stream": "deepseek",
                },
            )
            session.add(assistant_message)
            chat_graph._update_conversation_context_from_chat_state(session, state)
            summary = ConversationMemory(
                recent_message_limit=MAX_CHAT_HISTORY_MESSAGES,
                compact_after_messages=CHAT_COMPACT_AFTER_MESSAGES,
            ).maybe_compact(
                session,
                conversation_id=state["conversation_id"],
                user_id=state["user_id"],
            )
            conversation.status = "idle"
            session.commit()
            session.refresh(user_message)
            session.refresh(assistant_message)
            return {
                **state,
                "user_message_id": user_message.id,
                "assistant_message_id": assistant_message.id,
                "conversation_summary_id": summary.id if summary else None,
            }

    def _stream_static_content(self, text: str) -> Generator[str, None, None]:
        chunks = self._chunk_text(text)
        for index, chunk in enumerate(chunks):
            yield self._event(StreamEventType.LLM_CHUNK, {"content": chunk})
            if index < len(chunks) - 1:
                time.sleep(self._STREAM_CHUNK_DELAY_SECONDS)

    def _chunk_text(self, text: str) -> list[str]:
        return [
            text[index : index + self._STREAM_CHUNK_SIZE]
            for index in range(0, len(text), self._STREAM_CHUNK_SIZE)
        ]

    @staticmethod
    def _safe_stream_error_message(exc: Exception) -> str:
        message = str(exc)
        if "Conversation not found" in message:
            return "当前会话不存在，或不属于当前用户。请刷新会话列表后重试。"
        return "流式响应中断了。请稍后重试，或刷新会话后再发一次。"

    @staticmethod
    def _event(event_type: StreamEventType, data: dict[str, Any]) -> str:
        return StreamEvent.create(event_type, data=data).to_sse()

    @contextmanager
    def _session_scope(self, db: Session | None):
        if db is not None:
            yield db
            return
        with SessionLocal() as session:
            yield session
