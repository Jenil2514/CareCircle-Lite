from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import (
    ensure_circle_access,
    ensure_recipient_access,
    get_current_member,
    get_member_circle_ids,
)
from app.models.schema import CareRecipient, CareTask, FamilyMember
from app.schemas.care import (
    ActivitySummaryOut,
    CareTaskCompleteRequest,
    CareTaskCreate,
    CareTaskOut,
    CareTaskUpdate,
    TaskCompleteResponse,
    TodayTasksResponse,
)
from app.services import task_service

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


async def _resolve_accessible_recipient_id(
    db: AsyncSession, member_id: int, recipient_id: int | None
) -> int | None:
    if recipient_id is not None:
        await ensure_recipient_access(db, member_id, recipient_id)
        return recipient_id

    circle_ids = await get_member_circle_ids(db, member_id)
    stmt = select(CareRecipient.id).order_by(CareRecipient.id)
    if circle_ids:
        stmt = stmt.where(
            or_(
                CareRecipient.circle_id.in_(circle_ids),
                CareRecipient.circle_id.is_(None),
            )
        )
    else:
        stmt = stmt.where(CareRecipient.circle_id.is_(None))
    return (await db.execute(stmt)).scalars().first()


async def _ensure_task_access(
    db: AsyncSession, member_id: int, task_id: int
) -> None:
    stmt = (
        select(CareTask)
        .options(selectinload(CareTask.recipient))
        .where(CareTask.id == task_id)
    )
    task = (await db.execute(stmt)).scalar_one_or_none()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found",
        )
    if task.recipient is not None:
        await ensure_circle_access(db, member_id, task.recipient.circle_id)


@router.get("/today", response_model=TodayTasksResponse)
async def get_today_tasks(
    recipient_id: int | None = Query(default=None),
    utc_offset_minutes: int = Query(
        default=0,
        description="Client UTC offset in minutes (e.g. +330 for IST, -300 for EST)",
    ),
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> TodayTasksResponse:
    """Return today's tasks grouped into overdue, due, and done."""
    resolved_recipient_id = await _resolve_accessible_recipient_id(
        db, current_member.id, recipient_id
    )
    if resolved_recipient_id is None:
        return await task_service.get_today_summary(
            db=db, recipient_id=-1, utc_offset_minutes=utc_offset_minutes
        )
    return await task_service.get_today_summary(
        db=db,
        recipient_id=resolved_recipient_id,
        utc_offset_minutes=utc_offset_minutes,
    )


@router.get("/activity", response_model=ActivitySummaryOut)
async def get_task_activity(
    period: Literal["weekly", "monthly"] = Query(default="weekly"),
    recipient_id: int | None = Query(default=None),
    utc_offset_minutes: int = Query(default=0),
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> ActivitySummaryOut:
    """Return weekly or monthly daily completion activity summary."""
    if recipient_id is not None:
        await ensure_recipient_access(db, current_member.id, recipient_id)
        return await task_service.get_activity_summary(
            db=db,
            period=period,
            recipient_id=recipient_id,
            utc_offset_minutes=utc_offset_minutes,
        )

    circle_ids = await get_member_circle_ids(db, current_member.id)
    return await task_service.get_activity_summary(
        db=db,
        period=period,
        recipient_id=None,
        utc_offset_minutes=utc_offset_minutes,
        allowed_circle_ids=circle_ids,
    )


@router.get("", response_model=list[CareTaskOut])
async def list_tasks(
    recipient_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> list[CareTaskOut]:
    """List care tasks with optional status, category, or recipient filters."""
    if recipient_id is not None:
        await ensure_recipient_access(db, current_member.id, recipient_id)
        return await task_service.list_tasks(
            db=db,
            recipient_id=recipient_id,
            task_status=status_filter,
            category=category,
        )

    circle_ids = await get_member_circle_ids(db, current_member.id)
    tasks = await task_service.list_tasks(
        db=db,
        recipient_id=None,
        task_status=status_filter,
        category=category,
    )
    if not tasks:
        return []
    r_stmt = select(CareRecipient.id, CareRecipient.circle_id)
    recipient_circles = {
        row[0]: row[1] for row in (await db.execute(r_stmt)).all()
    }
    return [
        t
        for t in tasks
        if recipient_circles.get(t.recipient_id) is None
        or recipient_circles.get(t.recipient_id) in circle_ids
    ]


@router.post("", response_model=CareTaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: CareTaskCreate,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> CareTaskOut:
    """Create a new care task."""
    await ensure_recipient_access(db, current_member.id, payload.recipient_id)
    return await task_service.create_task(db=db, payload=payload)


@router.patch("/{task_id}", response_model=CareTaskOut)
async def update_task(
    task_id: int,
    payload: CareTaskUpdate,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> CareTaskOut:
    """Update an existing care task."""
    await _ensure_task_access(db, current_member.id, task_id)
    return await task_service.update_task(db=db, task_id=task_id, payload=payload)


@router.post("/{task_id}/complete", response_model=TaskCompleteResponse)
async def complete_task(
    task_id: int,
    payload: CareTaskCompleteRequest,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> TaskCompleteResponse:
    """One-tap mark done: records the authenticated caregiver and completion time."""
    await _ensure_task_access(db, current_member.id, task_id)
    if (
        payload.completed_by_id is not None
        and payload.completed_by_id != current_member.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot mark tasks complete on behalf of another user.",
        )
    return await task_service.complete_task(
        db=db, task_id=task_id, completed_by_id=current_member.id
    )


@router.post("/{task_id}/uncomplete", response_model=CareTaskOut)
async def uncomplete_task(
    task_id: int,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> CareTaskOut:
    """Revert a completed task back to pending."""
    await _ensure_task_access(db, current_member.id, task_id)
    return await task_service.uncomplete_task(db=db, task_id=task_id)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: int,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a care task."""
    await _ensure_task_access(db, current_member.id, task_id)
    await task_service.delete_task(db=db, task_id=task_id)
