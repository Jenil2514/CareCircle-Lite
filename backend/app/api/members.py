from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.schema import CareRecipient, FamilyMember
from app.schemas.care import CareRecipientOut, FamilyMemberOut

router = APIRouter(prefix="/api", tags=["care-circle"])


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
