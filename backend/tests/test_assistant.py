import json
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schema import CareRecipient, CareTask, FamilyMember


@pytest.mark.asyncio
async def test_assistant_sse_streaming_and_interaction_logging(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Assistant streams SSE chunks from today's tasks and logs question, context, answer, and latency."""
    recipient = (await db_session.execute(select(CareRecipient))).scalar_one()
    ravi = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Ravi"))
    ).scalar_one()

    now = datetime.now(timezone.utc)
    done_task = CareTask(
        recipient_id=recipient.id,
        title="9 am BP tablet",
        category="medicine",
        due_time=now - timedelta(minutes=30),
        status="completed",
        completed_by_id=ravi.id,
        completed_at=now - timedelta(minutes=20),
    )
    pending_task = CareTask(
        recipient_id=recipient.id,
        title="8 pm BP tablet",
        category="medicine",
        due_time=now + timedelta(minutes=30),
        status="pending",
    )
    db_session.add_all([done_task, pending_task])
    await db_session.commit()

    question = "What medicines are left for Mum today?"
    events: list[dict] = []

    async with client.stream(
        "POST",
        "/api/assistant/ask",
        json={"question": question, "recipient_id": recipient.id},
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))

    assert len(events) >= 2
    assert events[-1]["done"] is True
    assert events[-1]["latency_ms"] >= 1
    assert isinstance(events[-1]["log_id"], int)

    streamed_answer = "".join(e["token"] for e in events if not e["done"]).strip()
    assert "8 pm BP tablet" in streamed_answer
    assert "Ravi" in streamed_answer

    # Verify interaction was persisted in ai_assistant_logs
    logs_res = await client.get("/api/assistant/logs")
    assert logs_res.status_code == 200
    logs = logs_res.json()
    assert len(logs) == 1
    log = logs[0]
    assert log["question"] == question
    assert "9 am BP tablet" in log["context_sent"]
    assert "8 pm BP tablet" in log["context_sent"]
    assert log["answer"] == streamed_answer
    assert log["latency_ms"] == events[-1]["latency_ms"]


@pytest.mark.asyncio
async def test_home_screen_assistant_queries_specific_profile_without_selection(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Asking from the home screen (no recipient_id) scopes accurately to the mentioned profile."""
    grandpa = CareRecipient(
        name="Arthur Sharma",
        relationship_label="Grandpa",
        notes="Low-dose aspirin after breakfast.",
    )
    db_session.add(grandpa)
    await db_session.flush()

    ravi = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Ravi"))
    ).scalar_one()

    now = datetime.now(timezone.utc)
    db_session.add(
        CareTask(
            recipient_id=grandpa.id,
            title="Aspirin 75mg",
            category="medicine",
            due_time=now - timedelta(minutes=20),
            status="completed",
            completed_by_id=ravi.id,
            completed_at=now - timedelta(minutes=10),
        )
    )
    await db_session.commit()

    events: list[dict] = []
    async with client.stream(
        "POST",
        "/api/assistant/ask",
        json={"question": "Did Grandpa take his medicine today?"},
    ) as response:
        assert response.status_code == 200
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))

    answer = "".join(e["token"] for e in events if not e["done"]).strip()
    assert "Aspirin 75mg" in answer
    assert "Ravi" in answer

