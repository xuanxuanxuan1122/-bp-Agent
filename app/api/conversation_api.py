from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.schemas.conversation_schema import (
    ConversationCloseResponse,
    ConversationCreate,
    ConversationOut,
    MessageCreate,
    MessageResponse,
)
from app.services.chat_agent_service import ChatAgentService
from app.services.conversation_service import ConversationService
from app.storage.database import get_db
from app.storage.models import Conversation


router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.post("", response_model=ConversationOut)
def create_conversation(
    payload: ConversationCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    return ConversationService().create(
        db,
        user_id=user_id,
        title=payload.title,
        is_temporary=payload.temporary,
    )


@router.post("/{conversation_id}/close", response_model=ConversationCloseResponse)
def close_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        return ConversationService().close(db, conversation_id=conversation_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{conversation_id}/messages", response_model=MessageResponse)
def send_message(
    conversation_id: str,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        conversation, user_message, assistant_message, result = ConversationService().handle_message(
            db,
            conversation_id=conversation_id,
            user_id=user_id,
            payload=payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return MessageResponse(
        conversation=conversation,
        user_message=user_message,
        assistant_message=assistant_message,
        result=result,
    )


@router.post("/{conversation_id}/chat", response_model=MessageResponse)
def chat_message(
    conversation_id: str,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        conversation, user_message, assistant_message, result = ChatAgentService().handle_message(
            db,
            conversation_id=conversation_id,
            user_id=user_id,
            payload=payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return MessageResponse(
        conversation=conversation,
        user_message=user_message,
        assistant_message=assistant_message,
        result=result,
    )


@router.post("/{conversation_id}/chat/stream")
def chat_message_stream(
    conversation_id: str,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return StreamingResponse(
        ChatAgentService().stream_message(
            conversation_id=conversation_id,
            user_id=user_id,
            content=payload.content,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
