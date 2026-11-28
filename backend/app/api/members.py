from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.schema import CareRecipient, FamilyMember
from app.schemas.care import (
    CareRecipientCreate,
    CareRecipientOut,
    FamilyMemberOut,
    MemberLoginRequest,
    RecipientOverviewOut,
)
from app.services import task_service

router = APIRouter(prefix="/api", tags=["care-circle"])

AVATAR_PALETTE = [
    "#2563EB",  # Blue
    "#7C3AED",  # Violet
    "#059669",  # Emerald
    "#D97706",  # Amber
    "#DB2777",  # Pink
    "#0891B2",  # Cyan
    "#DC2626",  # Red
    "#4F46E5",  # Indigo
]


@router.get("/recipients", response_model=list[CareRecipientOut])
async def list_recipients(db: AsyncSession = Depends(get_db)) -> list[CareRecipientOut]:
    """List care recipients (aging parents)."""
    result = await db.execute(select(CareRecipient).order_by(CareRecipient.id))
    return list(result.scalars().all())


@router.get("/recipients/overview", response_model=list[RecipientOverviewOut])
async def list_recipients_overview(
    utc_offset_minutes: int = Query(default=0),
    db: AsyncSession = Depends(get_db),
) -> list[RecipientOverviewOut]:
    """List all care recipients with today's adherence percentage and task counts."""
    return await task_service.get_recipients_overview(
        db=db, utc_offset_minutes=utc_offset_minutes
    )


@router.post(
    "/recipients",
    response_model=CareRecipientOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_recipient(
    payload: CareRecipientCreate,
    db: AsyncSession = Depends(get_db),
) -> CareRecipientOut:
    """Create a new care recipient profile."""
    recipient = CareRecipient(
        name=payload.name.strip(),
        relationship_label=payload.relationship_label.strip(),
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(recipient)
    await db.commit()
    await db.refresh(recipient)
    return recipient


@router.get("/members", response_model=list[FamilyMemberOut])
async def list_family_members(
    db: AsyncSession = Depends(get_db),
) -> list[FamilyMemberOut]:
    """List family members and caregivers in the care circle."""
    result = await db.execute(select(FamilyMember).order_by(FamilyMember.id))
    return list(result.scalars().all())


@router.post("/members/login", response_model=FamilyMemberOut)
async def login_or_onboard_member(
    payload: MemberLoginRequest,
    db: AsyncSession = Depends(get_db),
) -> FamilyMemberOut:
    """Sign in an existing family member or onboard a new one with their relation."""
    clean_name = payload.name.strip()
    clean_relation = payload.relation.strip()

    stmt = select(FamilyMember).where(
        func.lower(FamilyMember.name) == clean_name.lower()
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing is not None:
        if clean_relation:
            existing.role = clean_relation
            await db.commit()
            await db.refresh(existing)
        return existing

    total_members = (
        await db.execute(select(func.count()).select_from(FamilyMember))
    ).scalar_one()
    color = AVATAR_PALETTE[total_members % len(AVATAR_PALETTE)]

    new_member = FamilyMember(
        name=clean_name,
        role=clean_relation,
        avatar_color=color,
    )
    db.add(new_member)
    await db.commit()
    await db.refresh(new_member)
    return new_member
