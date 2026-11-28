from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.schema import CareRecipient, FamilyMember
from app.schemas.care import CareRecipientOut, FamilyMemberOut, MemberLoginRequest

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
