from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.assistant import AIAssistantLogOut, AssistantAskRequest
from app.services import assistant_service

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/ask")
async def ask_about_today(
    payload: AssistantAskRequest,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream an answer about today's care tasks via Server-Sent Events (SSE)."""
    stream = assistant_service.stream_assistant_response(
        db=db,
        question=payload.question,
        circle_id=payload.circle_id,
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
    db: AsyncSession = Depends(get_db),
) -> list[AIAssistantLogOut]:
    """Return logged AI assistant questions, contexts, answers, and latencies."""
    return await assistant_service.list_assistant_logs(
        db=db, limit=limit, recipient_id=recipient_id, circle_id=circle_id
    )
