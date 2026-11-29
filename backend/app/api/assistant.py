from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    ensure_circle_access,
    ensure_recipient_access,
    get_current_member,
    get_member_circle_ids,
)
from app.models.schema import FamilyMember
from app.schemas.assistant import AIAssistantLogOut, AssistantAskRequest
from app.services import assistant_service

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/ask")
async def ask_about_today(
    payload: AssistantAskRequest,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream an answer about today's care tasks via Server-Sent Events (SSE)."""
    await ensure_circle_access(db, current_member.id, payload.circle_id)
    await ensure_recipient_access(db, current_member.id, payload.recipient_id)

    circle_id = payload.circle_id
    if circle_id is None and payload.recipient_id is None:
        circle_ids = await get_member_circle_ids(db, current_member.id)
        if len(circle_ids) == 1:
            circle_id = next(iter(circle_ids))

    stream = assistant_service.stream_assistant_response(
        db=db,
        question=payload.question,
        circle_id=circle_id,
        recipient_id=payload.recipient_id,
        utc_offset_minutes=payload.utc_offset_minutes,
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/logs", response_model=list[AIAssistantLogOut])
async def get_assistant_logs(
    limit: int = Query(default=25, ge=1, le=100),
    circle_id: int | None = Query(default=None),
    recipient_id: int | None = Query(default=None),
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> list[AIAssistantLogOut]:
    """Return logged AI assistant questions, contexts, answers, and latencies."""
    await ensure_circle_access(db, current_member.id, circle_id)
    await ensure_recipient_access(db, current_member.id, recipient_id)

    logs = await assistant_service.list_assistant_logs(
        db=db, limit=limit, recipient_id=recipient_id, circle_id=circle_id
    )
    if circle_id is None and recipient_id is None:
        circle_ids = await get_member_circle_ids(db, current_member.id)
        logs = [
            log
            for log in logs
            if log.circle_id is None or log.circle_id in circle_ids
        ]
    return logs
