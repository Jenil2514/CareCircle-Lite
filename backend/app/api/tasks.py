from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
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


@router.get("/today", response_model=TodayTasksResponse)
async def get_today_tasks(
    recipient_id: int | None = Query(default=None),
    utc_offset_minutes: int = Query(
        default=0,
        description="Client UTC offset in minutes (e.g. +330 for IST, -300 for EST)",
    ),
    db: AsyncSession = Depends(get_db),
) -> TodayTasksResponse:
    """Return today's tasks grouped into overdue, due, and done."""
    return await task_service.get_today_summary(
        db=db,
        recipient_id=recipient_id,
        utc_offset_minutes=utc_offset_minutes,
    )


@router.get("/activity", response_model=ActivitySummaryOut)
async def get_task_activity(
    period: Literal["weekly", "monthly"] = Query(default="weekly"),
    recipient_id: int | None = Query(default=None),
    utc_offset_minutes: int = Query(default=0),
    db: AsyncSession = Depends(get_db),
) -> ActivitySummaryOut:
    """Return weekly or monthly daily completion activity summary."""
    return await task_service.get_activity_summary(
        db=db,
        period=period,
        recipient_id=recipient_id,
        utc_offset_minutes=utc_offset_minutes,
    )


@router.get("", response_model=list[CareTaskOut])
async def list_tasks(
    recipient_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[CareTaskOut]:
    """List care tasks with optional status, category, or recipient filters."""
    return await task_service.list_tasks(
        db=db,
        recipient_id=recipient_id,
        task_status=status_filter,
        category=category,
    )


@router.post("", response_model=CareTaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: CareTaskCreate,
    db: AsyncSession = Depends(get_db),
) -> CareTaskOut:
    """Create a new care task."""
    return await task_service.create_task(db=db, payload=payload)


@router.patch("/{task_id}", response_model=CareTaskOut)
async def update_task(
    task_id: int,
    payload: CareTaskUpdate,
    db: AsyncSession = Depends(get_db),
) -> CareTaskOut:
    """Update an existing care task."""
    return await task_service.update_task(db=db, task_id=task_id, payload=payload)


@router.post("/{task_id}/complete", response_model=TaskCompleteResponse)
async def complete_task(
    task_id: int,
    payload: CareTaskCompleteRequest,
    db: AsyncSession = Depends(get_db),
) -> TaskCompleteResponse:
    """One-tap mark done: records who completed the task and when."""
    return await task_service.complete_task(
        db=db, task_id=task_id, completed_by_id=payload.completed_by_id
    )


@router.post("/{task_id}/uncomplete", response_model=CareTaskOut)
async def uncomplete_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
) -> CareTaskOut:
    """Revert a completed task back to pending."""
    return await task_service.uncomplete_task(db=db, task_id=task_id)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a care task."""
    await task_service.delete_task(db=db, task_id=task_id)
