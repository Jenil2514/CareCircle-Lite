from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.schema import (
    CareCircle,
    CareCircleMembership,
    CareRecipient,
    FamilyMember,
    InviteLink,
    MemberRecipientRelation,
)
from app.schemas.care import (
    CareCircleOut,
    CareRecipientCreate,
    CareRecipientOut,
    FamilyMemberOut,
    MemberLoginRequest,
    MemberRelationOut,
    MemberRelationUpsert,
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


async def _get_member_circles(db: AsyncSession, member_id: int) -> list[CareCircle]:
    stmt = (
        select(CareCircle)
        .join(
            CareCircleMembership,
            CareCircleMembership.circle_id == CareCircle.id,
        )
        .where(CareCircleMembership.member_id == member_id)
        .order_by(CareCircle.id)
    )
    return list((await db.execute(stmt)).scalars().all())


def _build_member_out(
    member: FamilyMember, circles: list[CareCircle], active_circle_id: int | None
) -> FamilyMemberOut:
    return FamilyMemberOut(
        id=member.id,
        name=member.name,
        role=member.role,
        relation=member.relation,
        avatar_color=member.avatar_color,
        circle_id=active_circle_id,
        circles=[CareCircleOut.model_validate(c) for c in circles],
    )


@router.get("/recipients", response_model=list[CareRecipientOut])
async def list_recipients(
    circle_id: int | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[CareRecipientOut]:
    """List care recipients (optionally scoped to a specific care circle)."""
    stmt = select(CareRecipient).order_by(CareRecipient.id)
    if circle_id is not None:
        stmt = stmt.where(CareRecipient.circle_id == circle_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/recipients/overview", response_model=list[RecipientOverviewOut])
async def list_recipients_overview(
    circle_id: int | None = Query(default=None),
    utc_offset_minutes: int = Query(default=0),
    db: AsyncSession = Depends(get_db),
) -> list[RecipientOverviewOut]:
    """List care recipients with today's adherence percentage and task counts."""
    return await task_service.get_recipients_overview(
        db=db, utc_offset_minutes=utc_offset_minutes, circle_id=circle_id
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
    """Create a new care recipient profile inside the specified circle."""
    recipient = CareRecipient(
        circle_id=payload.circle_id,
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
    circle_id: int | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[FamilyMemberOut]:
    """List family members (optionally scoped to a circle)."""
    if circle_id is not None:
        stmt = (
            select(FamilyMember)
            .join(
                CareCircleMembership,
                CareCircleMembership.member_id == FamilyMember.id,
            )
            .where(CareCircleMembership.circle_id == circle_id)
            .order_by(FamilyMember.id)
        )
    else:
        stmt = select(FamilyMember).order_by(FamilyMember.id)
    members = list((await db.execute(stmt)).scalars().all())
    out: list[FamilyMemberOut] = []
    for m in members:
        circles = await _get_member_circles(db, m.id)
        out.append(
            _build_member_out(
                m, circles, circles[0].id if circles else None
            )
        )
    return out


@router.post("/members/login", response_model=FamilyMemberOut)
async def login_or_onboard_member(
    payload: MemberLoginRequest,
    db: AsyncSession = Depends(get_db),
) -> FamilyMemberOut:
    """Sign in or onboard a caregiver.

    - New user WITHOUT a valid invite_token -> creates a blank new CareCircle.
    - New or existing user WITH a valid invite_token -> joins the inviter's CareCircle.
    """
    clean_name = payload.name.strip()
    clean_relation = payload.relation.strip() if payload.relation else None

    invited_circle_id: int | None = None
    if payload.invite_token:
        invite = (
            await db.execute(
                select(InviteLink).where(InviteLink.token == payload.invite_token)
            )
        ).scalar_one_or_none()
        if invite is not None and invite.circle_id is not None:
            if task_service.ensure_utc(invite.expires_at) > datetime.now(timezone.utc):
                invited_circle_id = invite.circle_id

    stmt = select(FamilyMember).where(
        func.lower(FamilyMember.name) == clean_name.lower()
    )
    member = (await db.execute(stmt)).scalar_one_or_none()

    if member is not None:
        if clean_relation:
            member.role = clean_relation
        circles = await _get_member_circles(db, member.id)
        if invited_circle_id is not None and not any(
            c.id == invited_circle_id for c in circles
        ):
            db.add(
                CareCircleMembership(circle_id=invited_circle_id, member_id=member.id)
            )
            await db.commit()
            circles = await _get_member_circles(db, member.id)
        elif not circles:
            new_circle = CareCircle(name=f"{member.name}'s Care Circle")
            db.add(new_circle)
            await db.flush()
            db.add(CareCircleMembership(circle_id=new_circle.id, member_id=member.id))
            await db.commit()
            circles = [new_circle]
        else:
            await db.commit()

        active_circle_id = (
            invited_circle_id
            if invited_circle_id is not None
            else (circles[0].id if circles else None)
        )
        return _build_member_out(member, circles, active_circle_id)

    # Brand new caregiver
    total_members = (
        await db.execute(select(func.count()).select_from(FamilyMember))
    ).scalar_one()
    color = AVATAR_PALETTE[total_members % len(AVATAR_PALETTE)]

    new_member = FamilyMember(
        name=clean_name,
        role=clean_relation or "Caregiver",
        avatar_color=color,
    )
    db.add(new_member)
    await db.flush()

    if invited_circle_id is not None:
        target_circle_id = invited_circle_id
    else:
        blank_circle = CareCircle(name=f"{clean_name}'s Care Circle")
        db.add(blank_circle)
        await db.flush()
        target_circle_id = blank_circle.id

    db.add(CareCircleMembership(circle_id=target_circle_id, member_id=new_member.id))
    await db.commit()
    await db.refresh(new_member)

    circles = await _get_member_circles(db, new_member.id)
    return _build_member_out(new_member, circles, target_circle_id)


@router.get("/members/{member_id}/circles", response_model=list[CareCircleOut])
async def list_member_circles(
    member_id: int,
    db: AsyncSession = Depends(get_db),
) -> list[CareCircleOut]:
    """List all care circles a caregiver belongs to."""
    circles = await _get_member_circles(db, member_id)
    return [CareCircleOut.model_validate(c) for c in circles]


@router.get("/members/{member_id}/relations", response_model=list[MemberRelationOut])
async def list_member_relations(
    member_id: int,
    db: AsyncSession = Depends(get_db),
) -> list[MemberRelationOut]:
    """Return saved per-profile relations for a caregiver."""
    stmt = select(MemberRecipientRelation).where(
        MemberRecipientRelation.member_id == member_id
    )
    return list((await db.execute(stmt)).scalars().all())


@router.put("/members/{member_id}/relations", response_model=MemberRelationOut)
async def set_member_relation(
    member_id: int,
    payload: MemberRelationUpsert,
    db: AsyncSession = Depends(get_db),
) -> MemberRelationOut:
    """Save or update a caregiver's relation for a specific care profile."""
    member = await db.get(FamilyMember, member_id)
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Family member {member_id} not found",
        )
    recipient = await db.get(CareRecipient, payload.recipient_id)
    if recipient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Care recipient {payload.recipient_id} not found",
        )

    clean_relation = payload.relation.strip()
    stmt = select(MemberRecipientRelation).where(
        MemberRecipientRelation.member_id == member_id,
        MemberRecipientRelation.recipient_id == payload.recipient_id,
    )
    rel = (await db.execute(stmt)).scalar_one_or_none()
    if rel is not None:
        rel.relation = clean_relation
    else:
        rel = MemberRecipientRelation(
            member_id=member_id,
            recipient_id=payload.recipient_id,
            relation=clean_relation,
        )
        db.add(rel)

    await db.commit()
    await db.refresh(rel)
    return rel
