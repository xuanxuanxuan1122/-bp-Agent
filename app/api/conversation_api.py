from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.schemas.bp_analysis_schema import BPAnalysisStartResponse
from app.schemas.bp_conversation_schema import BPConversationContextResponse, BPConversationUploadResponse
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
from app.services.bp_analysis_service import BPAnalysisService
from app.services.conversation_context_service import ConversationContextService
from app.services.chat_agent_service import ChatAgentService
from app.services.conversation_service import ConversationService
from app.services.file_parse_service import FileParseService
from app.services.file_service import FileService
from app.services.project_service import ProjectService
from app.storage.database import get_db
from app.storage.models import BPAnalysis, Conversation, FileAsset, Project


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


@router.post("/{conversation_id}/files/bp", response_model=BPConversationUploadResponse)
async def upload_bp_to_conversation(
    conversation_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    try:
        file_asset = await FileService().save_upload(db, upload=file, user_id=user_id, conversation_id=conversation_id)
        parsed_file = FileParseService().parse_file(db, file_id=file_asset.id, user_id=user_id)
        project_id = None
        profile_payload = None
        markdown_summary = ""
        if parsed_file.parse_status == "success":
            project, profile, markdown_summary = ProjectService().extract_from_file(
                db,
                file_id=file_asset.id,
                user_id=user_id,
            )
            project_id = project.id
            profile_payload = profile.model_dump()
        db.refresh(file_asset)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return BPConversationUploadResponse(
        conversation_id=conversation_id,
        file_id=file_asset.id,
        parse_status=file_asset.parse_status,
        project_id=project_id,
        profile=profile_payload,
        markdown_summary=markdown_summary,
        suggested_questions=[
            "这份 BP 最大的问题是什么？",
            "投资人最可能质疑哪里？",
            "商业模式讲得通吗？",
            "帮我做一份完整 BP 诊断。",
        ],
    )


@router.get("/{conversation_id}/bp-context", response_model=BPConversationContextResponse)
def get_conversation_bp_context(
    conversation_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return _bp_context_payload(db, conversation=conversation, user_id=user_id)


@router.post("/{conversation_id}/bp/analyze", response_model=BPAnalysisStartResponse)
def analyze_conversation_bp(
    conversation_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if not conversation.current_project_id:
        raise HTTPException(status_code=422, detail="Current conversation has no bound BP project.")
    try:
        service = BPAnalysisService()
        analysis = service.start_analysis(db, project_id=conversation.current_project_id, user_id=user_id)
        task_id = service.enqueue_analysis(db, analysis_id=analysis.id)
        db.refresh(analysis)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return BPAnalysisStartResponse(analysis=analysis, task_id=task_id)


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
    except ValidationError as exc:
        raise HTTPException(status_code=500, detail="Chat routing failed. Please retry later.") from exc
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


def _bp_context_payload(db: Session, *, conversation: Conversation, user_id: str) -> BPConversationContextResponse:
    file_asset = db.get(FileAsset, conversation.current_file_id) if conversation.current_file_id else None
    if file_asset and file_asset.user_id != user_id:
        file_asset = None
    project = db.get(Project, conversation.current_project_id) if conversation.current_project_id else None
    if project and project.user_id != user_id:
        project = None
    latest = None
    if project:
        latest = (
            db.query(BPAnalysis)
            .filter(BPAnalysis.project_id == project.id, BPAnalysis.user_id == user_id)
            .order_by(BPAnalysis.created_at.desc())
            .first()
        )
    parsed_pages = file_asset.parsed_json.get("pages", []) if file_asset and file_asset.parsed_json else []
    latest_payload = None
    if latest:
        latest_payload = {
            "id": latest.id,
            "status": latest.status,
            "overall_score": float(latest.overall_score) if latest.overall_score is not None else None,
            "analysis_json": latest.analysis_json,
        }
    return BPConversationContextResponse(
        conversation_id=conversation.id,
        current_file_id=file_asset.id if file_asset else None,
        current_project_id=project.id if project else None,
        status=conversation.status,
        parse_status=file_asset.parse_status if file_asset else None,
        markdown_parse_status=(file_asset.parsed_json or {}).get("markdown_parse_status") if file_asset else None,
        markdown_quality=(file_asset.parsed_json or {}).get("markdown_quality") if file_asset else None,
        page_count=len(parsed_pages),
        project_profile=project.profile if project else None,
        latest_analysis=latest_payload,
    )
