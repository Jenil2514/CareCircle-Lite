import calendar
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.schema import CareRecipient, CareTask, FamilyMember
from app.schemas.care import (
    ActivityDayOut,
    ActivitySummaryOut,
    CareTaskCreate,
    CareTaskUpdate,
    RecipientOverviewOut,
    TaskCompleteResponse,
    TodayCounts,
    TodayTasksResponse,
)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize a naive or aware datetime to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_day_bounds_utc(
    now_utc: datetime, utc_offset_minutes: int = 0
) -> tuple[datetime, datetime]:
    """Return (day_start_utc, day_end_utc) for the local day defined by utc_offset_minutes.

    utc_offset_minutes is positive ahead of UTC (e.g. +330 for IST, -300 for EST).
    """
    offset = timedelta(minutes=utc_offset_minutes)
    local_now = now_utc + offset
    local_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    local_end = local_start + timedelta(days=1)
    return local_start - offset, local_end - offset


def group_today_tasks(
    tasks: list[CareTask],
    now_utc: datetime | None = None,
    utc_offset_minutes: int = 0,
) -> tuple[list[CareTask], list[CareTask], list[CareTask]]:
    """Group tasks into (overdue, due, done) for the current day.

    - overdue: pending tasks whose due_time is strictly before now_utc
    - due: pending tasks whose due_time is between now_utc and end of today
    - done: completed tasks due today or completed today
    """
    if now_utc is None:
        now_utc = datetime.now(timezone.utc)
    else:
        now_utc = ensure_utc(now_utc)

    day_start_utc, day_end_utc = get_day_bounds_utc(now_utc, utc_offset_minutes)

    overdue: list[CareTask] = []
    due: list[CareTask] = []
    done: list[CareTask] = []

    for task in tasks:
        due_utc = ensure_utc(task.due_time)
        if task.status == "completed":
            completed_utc = (
                ensure_utc(task.completed_at) if task.completed_at else None
            )
            due_today = day_start_utc <= due_utc < day_end_utc
            completed_today = (
                completed_utc is not None
                and day_start_utc <= completed_utc < day_end_utc
            )
            if due_today or completed_today:
                done.append(task)
        else:
            if due_utc < now_utc:
                overdue.append(task)
            elif now_utc <= due_utc < day_end_utc:
                due.append(task)

    overdue.sort(key=lambda t: ensure_utc(t.due_time))
    due.sort(key=lambda t: ensure_utc(t.due_time))
    done.sort(
        key=lambda t: ensure_utc(t.completed_at or t.due_time),
        reverse=True,
    )
    return overdue, due, done


async def get_today_summary(
    db: AsyncSession,
    recipient_id: int | None = None,
    utc_offset_minutes: int = 0,
) -> TodayTasksResponse:
    """Fetch care recipient and tasks grouped for the Today screen."""
    recipient_stmt = select(CareRecipient)
    if recipient_id is not None:
        recipient_stmt = recipient_stmt.where(CareRecipient.id == recipient_id)
    recipient = (await db.execute(recipient_stmt.order_by(CareRecipient.id))).scalars().first()

    task_stmt = select(CareTask).options(selectinload(CareTask.completed_by))
    if recipient is not None:
        task_stmt = task_stmt.where(CareTask.recipient_id == recipient.id)

    all_tasks = list((await db.execute(task_stmt)).scalars().all())
    now_utc = datetime.now(timezone.utc)
    overdue, due, done = group_today_tasks(
        all_tasks, now_utc=now_utc, utc_offset_minutes=utc_offset_minutes
    )

    total = len(overdue) + len(due) + len(done)
    adherence_percent = 100 if total == 0 else round((len(done) / total) * 100)

    return TodayTasksResponse(
        recipient=recipient,
        overdue=overdue,
        due=due,
        done=done,
        counts=TodayCounts(
            overdue=len(overdue),
            due=len(due),
            done=len(done),
            total=total,
        ),
        adherence_percent=adherence_percent,
        generated_at=now_utc,
    )


async def get_recipients_overview(
    db: AsyncSession,
    utc_offset_minutes: int = 0,
    circle_id: int | None = None,
) -> list[RecipientOverviewOut]:
    """Return care recipients (scoped to circle_id if given) with today's adherence metrics."""
    r_stmt = select(CareRecipient).order_by(CareRecipient.id)
    if circle_id is not None:
        r_stmt = r_stmt.where(CareRecipient.circle_id == circle_id)
    recipients = list((await db.execute(r_stmt)).scalars().all())
    all_tasks = list(
        (
            await db.execute(
                select(CareTask).options(selectinload(CareTask.completed_by))
            )
        )
        .scalars()
        .all()
    )
    now_utc = datetime.now(timezone.utc)

    tasks_by_recipient: dict[int, list[CareTask]] = {}
    for task in all_tasks:
        tasks_by_recipient.setdefault(task.recipient_id, []).append(task)

    overviews: list[RecipientOverviewOut] = []
    for recipient in recipients:
        r_tasks = tasks_by_recipient.get(recipient.id, [])
        overdue, due, done = group_today_tasks(
            r_tasks, now_utc=now_utc, utc_offset_minutes=utc_offset_minutes
        )
        total = len(overdue) + len(due) + len(done)
        adherence_percent = 100 if total == 0 else round((len(done) / total) * 100)
        last_completed = done[0] if done else None
        next_pending = overdue[0] if overdue else (due[0] if due else None)

        overviews.append(
            RecipientOverviewOut(
                recipient=recipient,
                counts=TodayCounts(
                    overdue=len(overdue),
                    due=len(due),
                    done=len(done),
                    total=total,
                ),
                adherence_percent=adherence_percent,
                last_completed_task=last_completed,
                next_pending_task=next_pending,
            )
        )

    return overviews


async def list_tasks(
    db: AsyncSession,
    recipient_id: int | None = None,
    task_status: str | None = None,
    category: str | None = None,
) -> list[CareTask]:
    """List care tasks with optional filters ordered by due_time ascending."""
    stmt = select(CareTask).options(selectinload(CareTask.completed_by))
    if recipient_id is not None:
        stmt = stmt.where(CareTask.recipient_id == recipient_id)
    if task_status is not None:
        stmt = stmt.where(CareTask.status == task_status)
    if category is not None:
        stmt = stmt.where(CareTask.category == category)
    stmt = stmt.order_by(CareTask.due_time.asc())
    return list((await db.execute(stmt)).scalars().all())


async def create_task(db: AsyncSession, payload: CareTaskCreate) -> CareTask:
    """Create a new care task after verifying the care recipient exists."""
    recipient = await db.get(CareRecipient, payload.recipient_id)
    if recipient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Care recipient {payload.recipient_id} not found",
        )

    task = CareTask(
        recipient_id=payload.recipient_id,
        title=payload.title.strip(),
        category=payload.category,
        due_time=ensure_utc(payload.due_time),
        status="pending",
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(task)
    await db.commit()

    stmt = (
        select(CareTask)
        .options(selectinload(CareTask.completed_by))
        .where(CareTask.id == task.id)
    )
    return (await db.execute(stmt)).scalar_one()


async def update_task(
    db: AsyncSession, task_id: int, payload: CareTaskUpdate
) -> CareTask:
    """Update mutable task fields."""
    stmt = (
        select(CareTask)
        .options(selectinload(CareTask.completed_by))
        .where(CareTask.id == task_id)
    )
    task = (await db.execute(stmt)).scalar_one_or_none()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "title" in updates and updates["title"] is not None:
        task.title = updates["title"].strip()
    if "category" in updates and updates["category"] is not None:
        task.category = updates["category"]
    if "due_time" in updates and updates["due_time"] is not None:
        task.due_time = ensure_utc(updates["due_time"])
    if "notes" in updates:
        task.notes = updates["notes"].strip() if updates["notes"] else None

    await db.commit()
    await db.refresh(task)
    return task


async def complete_task(
    db: AsyncSession, task_id: int, completed_by_id: int
) -> TaskCompleteResponse:
    """Mark a task completed idempotently, handling concurrent completions gracefully."""
    stmt = (
        select(CareTask)
        .options(selectinload(CareTask.completed_by))
        .where(CareTask.id == task_id)
        .with_for_update()
    )
    task = (await db.execute(stmt)).scalar_one_or_none()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found",
        )

    if task.status == "completed":
        who = task.completed_by.name if task.completed_by else "a family member"
        return TaskCompleteResponse(
            task=task,
            already_completed=True,
            message=f"Already marked done by {who}.",
        )

    member = await db.get(FamilyMember, completed_by_id)
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Family member {completed_by_id} not found",
        )

    task.status = "completed"
    task.completed_by_id = member.id
    task.completed_by = member
    task.completed_at = datetime.now(timezone.utc)
    await db.commit()

    refreshed = (
        await db.execute(
            select(CareTask)
            .options(selectinload(CareTask.completed_by))
            .where(CareTask.id == task.id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one()

    return TaskCompleteResponse(
        task=refreshed,
        already_completed=False,
        message=f"Marked done by {member.name}.",
    )


async def uncomplete_task(db: AsyncSession, task_id: int) -> CareTask:
    """Revert a task back to pending if marked done by mistake."""
    stmt = (
        select(CareTask)
        .options(selectinload(CareTask.completed_by))
        .where(CareTask.id == task_id)
    )
    task = (await db.execute(stmt)).scalar_one_or_none()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found",
        )

    task.status = "pending"
    task.completed_by_id = None
    task.completed_by = None
    task.completed_at = None
    await db.commit()

    return (
        await db.execute(
            select(CareTask)
            .options(selectinload(CareTask.completed_by))
            .where(CareTask.id == task.id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one()


async def delete_task(db: AsyncSession, task_id: int) -> None:
    """Delete a care task by ID."""
    task = await db.get(CareTask, task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found",
        )
    await db.delete(task)
    await db.commit()


async def get_activity_summary(
    db: AsyncSession,
    period: Literal["weekly", "monthly"] = "weekly",
    recipient_id: int | None = None,
    utc_offset_minutes: int = 0,
    allowed_circle_ids: set[int] | None = None,
) -> ActivitySummaryOut:
    """Return daily task completion progress for the past 7 days or current month."""
    offset = timedelta(minutes=utc_offset_minutes)
    now_utc = datetime.now(timezone.utc)
    local_today = (now_utc + offset).date()

    if period == "weekly":
        target_dates = [
            local_today - timedelta(days=offset_days)
            for offset_days in range(6, -1, -1)
        ]
        title = "This week"
    else:
        days_in_month = calendar.monthrange(local_today.year, local_today.month)[1]
        first_day = local_today.replace(day=1)
        target_dates = [
            first_day + timedelta(days=i) for i in range(days_in_month)
        ]
        title = local_today.strftime("%B %Y")

    stmt = select(CareTask)
    if recipient_id is not None:
        stmt = stmt.where(CareTask.recipient_id == recipient_id)
    elif allowed_circle_ids is not None:
        from sqlalchemy import or_

        r_stmt = select(CareRecipient.id).where(
            or_(
                CareRecipient.circle_id.in_(allowed_circle_ids),
                CareRecipient.circle_id.is_(None),
            )
            if allowed_circle_ids
            else CareRecipient.circle_id.is_(None)
        )
        allowed_r_ids = list((await db.execute(r_stmt)).scalars().all())
        if not allowed_r_ids:
            stmt = stmt.where(CareTask.recipient_id == -1)
        else:
            stmt = stmt.where(CareTask.recipient_id.in_(allowed_r_ids))
    tasks = list((await db.execute(stmt)).scalars().all())

    counts_by_date: dict[date, list[int]] = {}
    for t in tasks:
        local_day = (ensure_utc(t.due_time) + offset).date()
        bucket = counts_by_date.setdefault(local_day, [0, 0])
        bucket[1] += 1
        if t.status == "completed":
            bucket[0] += 1

    days_out: list[ActivityDayOut] = []
    total_done = 0
    total_tasks = 0
    completed_days = 0

    for d in target_dates:
        done_count, total_count = counts_by_date.get(d, [0, 0])
        total_done += done_count
        total_tasks += total_count

        if total_count == 0:
            day_status: Literal["complete", "partial", "pending", "empty"] = "empty"
        elif done_count == total_count:
            day_status = "complete"
            completed_days += 1
        elif done_count > 0:
            day_status = "partial"
        else:
            day_status = "pending"

        if period == "weekly":
            label = "Today" if d == local_today else d.strftime("%a")
        else:
            label = str(d.day)

        days_out.append(
            ActivityDayOut(
                date=d.isoformat(),
                label=label,
                done=done_count,
                total=total_count,
                status=day_status,
                is_today=d == local_today,
            )
        )

    return ActivitySummaryOut(
        period=period,
        title=title,
        days=days_out,
        total_done=total_done,
        total_tasks=total_tasks,
        completed_days=completed_days,
    )
