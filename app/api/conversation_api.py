from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.schemas.conversation_schema import (
    ConversationCloseResponse,
    ConversationContextOut,
    ConversationCreate,
    ConversationOut,
    ConversationUpdate,
    MessageCreate,
    MessageOut,
    MessageResponse,
)
from app.services.conversation_context_service import ConversationContextService
from app.services.chat_agent_service import ChatAgentService
from app.services.conversation_service import ConversationService
from app.storage.database import get_db
from app.storage.models import Conversation


router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    return ConversationService().list(db, user_id=user_id)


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


@router.get("/{conversation_id}", response_model=ConversationOut)
def get_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        return ConversationService().get(db, conversation_id=conversation_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{conversation_id}", response_model=ConversationOut)
def update_conversation(
    conversation_id: str,
    payload: ConversationUpdate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        return ConversationService().update(
            db,
            conversation_id=conversation_id,
            user_id=user_id,
            title=payload.title,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{conversation_id}", response_model=ConversationCloseResponse)
def delete_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        return ConversationService().delete(db, conversation_id=conversation_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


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


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
def list_conversation_messages(
    conversation_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        return ConversationService().list_messages(db, conversation_id=conversation_id, user_id=user_id)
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


@router.post("/{conversation_id}/reset-context", response_model=ConversationContextOut)
def reset_conversation_context(
    conversation_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        context = ConversationContextService().reset(db, user_id=user_id, conversation_id=conversation_id)
        db.commit()
        db.refresh(context)
        return context
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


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
            db=db,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
