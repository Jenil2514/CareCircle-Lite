from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.schema import (
    AIAssistantLog,
    CareCircle,
    CareCircleMembership,
    CareRecipient,
    CareTask,
    FamilyMember,
    InviteLink,
    MemberRecipientRelation,
)


def _clamp_earlier_today(now: datetime, desired_delta: timedelta) -> datetime:
    """Return a timestamp earlier today when possible, never crossing before 00:01 UTC."""
    day_start = now.replace(hour=0, minute=1, second=0, microsecond=0)
    candidate = now - desired_delta
    if candidate < day_start:
        return now - timedelta(minutes=1)
    return candidate


def _clamp_later_today(now: datetime, desired_delta: timedelta) -> datetime:
    """Return a timestamp later today, capped before 23:55 UTC."""
    day_end = now.replace(hour=23, minute=55, second=0, microsecond=0)
    candidate = now + desired_delta
    return min(candidate, day_end)


async def seed_initial_data(db: AsyncSession) -> None:
    """Populate initial care circle data if empty, or backfill circle_id on upgrades."""
    existing_recipients = (
        await db.execute(select(func.count()).select_from(CareRecipient))
    ).scalar_one()
    existing_circles = (
        await db.execute(select(func.count()).select_from(CareCircle))
    ).scalar_one()

    if existing_recipients > 0:
        if existing_circles == 0:
            default_circle = CareCircle(name="Sharma Family Circle")
            db.add(default_circle)
            await db.flush()

            await db.execute(
                update(CareRecipient)
                .where(CareRecipient.circle_id.is_(None))
                .values(circle_id=default_circle.id)
            )
            await db.execute(
                update(InviteLink)
                .where(InviteLink.circle_id.is_(None))
                .values(circle_id=default_circle.id)
            )
            await db.execute(
                update(AIAssistantLog)
                .where(AIAssistantLog.circle_id.is_(None))
                .values(circle_id=default_circle.id)
            )

            members = list((await db.execute(select(FamilyMember))).scalars().all())
            for m in members:
                db.add(
                    CareCircleMembership(circle_id=default_circle.id, member_id=m.id)
                )
            await db.commit()

        # Ensure seeded demo accounts are flagged for quick login on upgraded DBs
        existing_demo_count = (
            await db.execute(
                select(func.count())
                .select_from(FamilyMember)
                .where(FamilyMember.is_demo.is_(True))
            )
        ).scalar_one()
        if existing_demo_count == 0:
            demo_candidates = list(
                (
                    await db.execute(
                        select(FamilyMember).where(
                            FamilyMember.name.in_(["Ravi", "Priya", "Sarah", "Anita"])
                        )
                    )
                )
                .scalars()
                .all()
            )
            changed = False
            for m in demo_candidates:
                if m.password_hash is None:
                    m.password_hash = hash_password("care1234")
                    m.is_demo = True
                    changed = True
                elif verify_password("care1234", m.password_hash):
                    m.is_demo = True
                    changed = True
            if changed:
                await db.commit()
        return

    sharma_circle = CareCircle(name="Sharma Family Circle")
    db.add(sharma_circle)
    await db.flush()

    mum = CareRecipient(
        circle_id=sharma_circle.id,
        name="Eleanor Sharma",
        relationship_label="Mum",
        notes="Type 2 diabetes & mild hypertension. Prefers evening walks around 5:30 PM.",
    )
    grandpa = CareRecipient(
        circle_id=sharma_circle.id,
        name="Arthur Sharma",
        relationship_label="Grandpa",
        notes="Post-knee replacement recovery. Low-dose aspirin after breakfast.",
    )
    db.add_all([mum, grandpa])

    default_demo_hash = hash_password("care1234")
    ravi = FamilyMember(
        name="Ravi",
        role="Son",
        avatar_color="#2563EB",
        password_hash=default_demo_hash,
        is_demo=True,
    )
    priya = FamilyMember(
        name="Priya",
        role="Daughter",
        avatar_color="#7C3AED",
        password_hash=default_demo_hash,
        is_demo=True,
    )
    sarah = FamilyMember(
        name="Sarah",
        role="Visiting Nurse",
        avatar_color="#059669",
        password_hash=default_demo_hash,
        is_demo=True,
    )
    anita = FamilyMember(
        name="Anita",
        role="Daughter-in-law",
        avatar_color="#D97706",
        password_hash=default_demo_hash,
        is_demo=True,
    )
    db.add_all([ravi, priya, sarah, anita])
    await db.flush()

    db.add_all(
        [
            CareCircleMembership(circle_id=sharma_circle.id, member_id=ravi.id),
            CareCircleMembership(circle_id=sharma_circle.id, member_id=priya.id),
            CareCircleMembership(circle_id=sharma_circle.id, member_id=sarah.id),
            CareCircleMembership(circle_id=sharma_circle.id, member_id=anita.id),
            MemberRecipientRelation(
                member_id=ravi.id, recipient_id=mum.id, relation="Son"
            ),
            MemberRecipientRelation(
                member_id=ravi.id, recipient_id=grandpa.id, relation="Grandson"
            ),
            MemberRecipientRelation(
                member_id=priya.id, recipient_id=mum.id, relation="Daughter"
            ),
            MemberRecipientRelation(
                member_id=priya.id, recipient_id=grandpa.id, relation="Granddaughter"
            ),
            MemberRecipientRelation(
                member_id=sarah.id, recipient_id=mum.id, relation="Visiting Nurse"
            ),
            MemberRecipientRelation(
                member_id=sarah.id, recipient_id=grandpa.id, relation="Visiting Nurse"
            ),
            MemberRecipientRelation(
                member_id=anita.id, recipient_id=mum.id, relation="Daughter-in-law"
            ),
            MemberRecipientRelation(
                member_id=anita.id, recipient_id=grandpa.id, relation="Granddaughter-in-law"
            ),
        ]
    )

    now = datetime.now(timezone.utc)

    tasks = [
        # Mum's tasks
        CareTask(
            recipient_id=mum.id,
            title="9:00 AM Blood Pressure Tablet (Amlodipine 5mg)",
            category="medicine",
            due_time=_clamp_earlier_today(now, timedelta(hours=3)),
            status="completed",
            completed_by_id=ravi.id,
            completed_at=_clamp_earlier_today(now, timedelta(hours=2, minutes=50)),
            notes="Taken with breakfast and a full glass of water.",
        ),
        CareTask(
            recipient_id=mum.id,
            title="Lunch & Hydration Check",
            category="meal",
            due_time=_clamp_earlier_today(now, timedelta(hours=1, minutes=30)),
            status="completed",
            completed_by_id=priya.id,
            completed_at=_clamp_earlier_today(now, timedelta(hours=1, minutes=15)),
            notes="Had dal, rice, and 2 glasses of water.",
        ),
        CareTask(
            recipient_id=mum.id,
            title="Confirm Dr. Kapoor Cardiology Follow-up",
            category="appointment",
            due_time=now - timedelta(minutes=45),
            status="pending",
            notes="Call clinic reception (+91 98200-11223) to confirm Thursday 11 AM slot.",
        ),
        CareTask(
            recipient_id=mum.id,
            title="Afternoon Blood Sugar Check (Glucometer)",
            category="vitals",
            due_time=_clamp_later_today(now, timedelta(hours=1)),
            status="pending",
            notes="Log reading in notes after checking.",
        ),
        CareTask(
            recipient_id=mum.id,
            title="Evening Check-in Call",
            category="check_in",
            due_time=_clamp_later_today(now, timedelta(hours=2, minutes=30)),
            status="pending",
            notes="Ask if knee pain is better today.",
        ),
        CareTask(
            recipient_id=mum.id,
            title="8:00 PM Evening BP & Metformin Tablet",
            category="medicine",
            due_time=_clamp_later_today(now, timedelta(hours=4)),
            status="pending",
            notes="Give after dinner.",
        ),
        # Grandpa's tasks
        CareTask(
            recipient_id=grandpa.id,
            title="Aspirin 75mg (Morning Dose)",
            category="medicine",
            due_time=_clamp_earlier_today(now, timedelta(hours=4)),
            status="completed",
            completed_by_id=priya.id,
            completed_at=_clamp_earlier_today(now, timedelta(hours=3, minutes=45)),
            notes="Given with warm milk.",
        ),
        CareTask(
            recipient_id=grandpa.id,
            title="15-Min Knee Mobility Exercises",
            category="vitals",
            due_time=_clamp_earlier_today(now, timedelta(hours=2)),
            status="completed",
            completed_by_id=sarah.id,
            completed_at=_clamp_earlier_today(now, timedelta(hours=1, minutes=40)),
            notes="Completed full range-of-motion set without pain.",
        ),
        CareTask(
            recipient_id=grandpa.id,
            title="Evening Vitamin D & Calcium",
            category="medicine",
            due_time=_clamp_later_today(now, timedelta(hours=2)),
            status="pending",
            notes="Give after light evening snack.",
        ),
    ]

    # Seed completed tasks across the past 6 days so weekly/monthly activity shows real history
    for days_ago in range(1, 7):
        day_anchor = now - timedelta(days=days_ago)
        caregiver = [ravi, priya, sarah][days_ago % 3]
        tasks.extend(
            [
                CareTask(
                    recipient_id=mum.id,
                    title="Morning BP Tablet (Amlodipine 5mg)",
                    category="medicine",
                    due_time=day_anchor.replace(hour=4, minute=0, second=0, microsecond=0),
                    status="completed",
                    completed_by_id=caregiver.id,
                    completed_at=day_anchor.replace(hour=4, minute=10, second=0, microsecond=0),
                ),
                CareTask(
                    recipient_id=grandpa.id,
                    title="Aspirin 75mg (Morning Dose)",
                    category="medicine",
                    due_time=day_anchor.replace(hour=4, minute=30, second=0, microsecond=0),
                    status="completed",
                    completed_by_id=priya.id,
                    completed_at=day_anchor.replace(hour=4, minute=40, second=0, microsecond=0),
                ),
            ]
        )

    db.add_all(tasks)

    sample_logs = [
        AIAssistantLog(
            circle_id=sharma_circle.id,
            recipient_id=mum.id,
            scope="profile",
            question="Did Mum take her morning BP tablet?",
            context_sent="Seeded care summary for Eleanor Sharma (Mum).",
            answer="**Done Today for Mum**\n✅ 9:00 AM Blood Pressure Tablet (Amlodipine 5mg) — Ravi",
            latency_ms=42,
            model_used="context-synthesizer",
            created_at=_clamp_earlier_today(now, timedelta(hours=2)),
        ),
        AIAssistantLog(
            circle_id=sharma_circle.id,
            recipient_id=grandpa.id,
            scope="profile",
            question="How did Grandpa's morning physio go?",
            context_sent="Seeded care summary for Arthur Sharma (Grandpa).",
            answer="**Done Today for Grandpa**\n✅ 15-Min Knee Mobility Exercises — Sarah (completed full range-of-motion set without pain)",
            latency_ms=38,
            model_used="context-synthesizer",
            created_at=_clamp_earlier_today(now, timedelta(hours=1)),
        ),
    ]
    db.add_all(sample_logs)
    await db.commit()
