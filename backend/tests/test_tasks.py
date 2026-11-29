from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schema import CareRecipient, CareTask, FamilyMember
from app.services.task_service import group_today_tasks


def test_group_today_tasks_buckets_and_timezone_bounds() -> None:
    """Verify overdue, due, done grouping and exclusion of tomorrow's tasks."""
    now = datetime(2026, 11, 28, 10, 0, tzinfo=timezone.utc)

    overdue_task = CareTask(
        id=1,
        recipient_id=1,
        title="Morning BP Tablet",
        category="medicine",
        due_time=now - timedelta(hours=2),
        status="pending",
    )
    due_task = CareTask(
        id=2,
        recipient_id=1,
        title="Evening Check-in Call",
        category="check_in",
        due_time=now + timedelta(hours=4),
        status="pending",
    )
    done_task = CareTask(
        id=3,
        recipient_id=1,
        title="Breakfast & Water",
        category="meal",
        due_time=now - timedelta(hours=3),
        status="completed",
        completed_by_id=1,
        completed_at=now - timedelta(hours=2, minutes=45),
    )
    tomorrow_task = CareTask(
        id=4,
        recipient_id=1,
        title="Tomorrow Physiotherapy",
        category="appointment",
        due_time=now + timedelta(days=1),
        status="pending",
    )

    overdue, due, done = group_today_tasks(
        [tomorrow_task, due_task, done_task, overdue_task],
        now_utc=now,
        utc_offset_minutes=0,
    )

    assert [t.id for t in overdue] == [1]
    assert [t.id for t in due] == [2]
    assert [t.id for t in done] == [3]


@pytest.mark.asyncio
async def test_today_endpoint_groups_and_transitions_overdue_to_done(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Overdue pending tasks appear in overdue, then move to done upon completion."""
    recipient = (await db_session.execute(select(CareRecipient))).scalar_one()
    ravi = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Ravi"))
    ).scalar_one()

    now = datetime.now(timezone.utc)
    overdue_due_time = (now - timedelta(minutes=30)).isoformat()
    later_due_time = (now + timedelta(minutes=20)).isoformat()

    res1 = await client.post(
        "/api/tasks",
        json={
            "recipient_id": recipient.id,
            "title": "Missed Morning Medicine",
            "category": "medicine",
            "due_time": overdue_due_time,
        },
    )
    assert res1.status_code == 201
    overdue_id = res1.json()["id"]

    res2 = await client.post(
        "/api/tasks",
        json={
            "recipient_id": recipient.id,
            "title": "Afternoon Walk",
            "category": "other",
            "due_time": later_due_time,
        },
    )
    assert res2.status_code == 201
    upcoming_id = res2.json()["id"]

    # Check today grouping before completion
    today_before = await client.get("/api/tasks/today")
    assert today_before.status_code == 200
    body_before = today_before.json()
    assert [t["id"] for t in body_before["overdue"]] == [overdue_id]
    assert [t["id"] for t in body_before["due"]] == [upcoming_id]
    assert body_before["done"] == []
    assert body_before["counts"] == {"overdue": 1, "due": 1, "done": 0, "total": 2}

    # Mark overdue task done as Ravi
    complete_res = await client.post(
        f"/api/tasks/{overdue_id}/complete",
        json={"completed_by_id": ravi.id},
    )
    assert complete_res.status_code == 200
    complete_data = complete_res.json()
    assert complete_data["already_completed"] is False
    assert complete_data["task"]["status"] == "completed"
    assert complete_data["task"]["completed_by"]["name"] == "Ravi"
    assert complete_data["task"]["completed_at"] is not None

    # Today endpoint now shows it under done
    today_after = await client.get("/api/tasks/today")
    assert today_after.status_code == 200
    body_after = today_after.json()
    assert body_after["overdue"] == []
    assert [t["id"] for t in body_after["due"]] == [upcoming_id]
    assert [t["id"] for t in body_after["done"]] == [overdue_id]


@pytest.mark.asyncio
async def test_complete_task_idempotent_when_two_members_tap_done(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Simultaneous/repeated completions preserve the first caregiver attribution."""
    recipient = (await db_session.execute(select(CareRecipient))).scalar_one()
    ravi = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Ravi"))
    ).scalar_one()
    priya = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Priya"))
    ).scalar_one()

    create_res = await client.post(
        "/api/tasks",
        json={
            "recipient_id": recipient.id,
            "title": "8 PM BP Tablet",
            "category": "medicine",
            "due_time": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        },
    )
    task_id = create_res.json()["id"]

    first = await client.post(
        f"/api/tasks/{task_id}/complete",
        json={"completed_by_id": ravi.id},
    )
    assert first.status_code == 200
    assert first.json()["already_completed"] is False
    assert first.json()["task"]["completed_by"]["name"] == "Ravi"

    from app.core.security import create_access_token

    priya_token = create_access_token(priya.id, priya.name)
    second = await client.post(
        f"/api/tasks/{task_id}/complete",
        json={"completed_by_id": priya.id},
        headers={"Authorization": f"Bearer {priya_token}"},
    )
    assert second.status_code == 200
    second_body = second.json()
    assert second_body["already_completed"] is True
    assert second_body["task"]["completed_by"]["name"] == "Ravi"
    assert "Ravi" in second_body["message"]


@pytest.mark.asyncio
async def test_update_uncomplete_and_delete_task(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Verify task update, uncomplete reversion, and deletion endpoints."""
    recipient = (await db_session.execute(select(CareRecipient))).scalar_one()
    ravi = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Ravi"))
    ).scalar_one()

    create_res = await client.post(
        "/api/tasks",
        json={
            "recipient_id": recipient.id,
            "title": "Doctor Call",
            "category": "check_in",
            "due_time": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
        },
    )
    task_id = create_res.json()["id"]

    patch_res = await client.patch(
        f"/api/tasks/{task_id}",
        json={"title": "Call Dr. Kapoor", "notes": "Confirm Thursday slot"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Call Dr. Kapoor"
    assert patch_res.json()["notes"] == "Confirm Thursday slot"

    await client.post(
        f"/api/tasks/{task_id}/complete",
        json={"completed_by_id": ravi.id},
    )

    uncomplete_res = await client.post(f"/api/tasks/{task_id}/uncomplete")
    assert uncomplete_res.status_code == 200
    assert uncomplete_res.json()["status"] == "pending"
    assert uncomplete_res.json()["completed_by"] is None

    delete_res = await client.delete(f"/api/tasks/{task_id}")
    assert delete_res.status_code == 204


@pytest.mark.asyncio
async def test_weekly_and_monthly_activity_endpoint(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Activity endpoint aggregates completed and pending tasks by day for weekly/monthly views."""
    recipient = (await db_session.execute(select(CareRecipient))).scalar_one()
    ravi = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Ravi"))
    ).scalar_one()

    now = datetime.now(timezone.utc)
    yesterday_done = CareTask(
        recipient_id=recipient.id,
        title="Yesterday BP Tablet",
        category="medicine",
        due_time=now - timedelta(days=1),
        status="completed",
        completed_by_id=ravi.id,
        completed_at=now - timedelta(days=1),
    )
    today_pending = CareTask(
        recipient_id=recipient.id,
        title="Today Check-in",
        category="check_in",
        due_time=now + timedelta(minutes=30),
        status="pending",
    )
    db_session.add_all([yesterday_done, today_pending])
    await db_session.commit()

    weekly_res = await client.get("/api/tasks/activity?period=weekly")
    assert weekly_res.status_code == 200
    weekly = weekly_res.json()
    assert weekly["period"] == "weekly"
    assert len(weekly["days"]) == 7
    assert weekly["days"][-1]["is_today"] is True
    assert weekly["days"][-1]["status"] == "pending"
    assert weekly["days"][-2]["status"] == "complete"
    assert weekly["completed_days"] >= 1

    monthly_res = await client.get("/api/tasks/activity?period=monthly")
    assert monthly_res.status_code == 200
    monthly = monthly_res.json()
    assert monthly["period"] == "monthly"
    assert len(monthly["days"]) >= 28
    assert monthly["total_tasks"] == 2
    assert monthly["total_done"] == 1
