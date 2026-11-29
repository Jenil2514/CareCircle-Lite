from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import (
    authenticate_member,
    build_member_out,
    get_member_circles,
)
from app.core.database import get_db
from app.core.security import (
    ensure_circle_access,
    ensure_recipient_access,
    get_current_member,
    get_member_circle_ids,
)
from app.models.schema import (
    CareCircleMembership,
    CareRecipient,
    FamilyMember,
    MemberRecipientRelation,
)
from app.schemas.care import (
    AuthTokenResponse,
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


@router.get("/recipients", response_model=list[CareRecipientOut])
async def list_recipients(
    circle_id: int | None = Query(default=None),
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> list[CareRecipientOut]:
    """List care recipients accessible to the authenticated caregiver."""
    stmt = select(CareRecipient).order_by(CareRecipient.id)
    if circle_id is not None:
        await ensure_circle_access(db, current_member.id, circle_id)
        stmt = stmt.where(CareRecipient.circle_id == circle_id)
    else:
        circle_ids = await get_member_circle_ids(db, current_member.id)
        if circle_ids:
            stmt = stmt.where(
                or_(
                    CareRecipient.circle_id.in_(circle_ids),
                    CareRecipient.circle_id.is_(None),
                )
            )
        else:
            stmt = stmt.where(CareRecipient.circle_id.is_(None))
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/recipients/overview", response_model=list[RecipientOverviewOut])
async def list_recipients_overview(
    circle_id: int | None = Query(default=None),
    utc_offset_minutes: int = Query(default=0),
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> list[RecipientOverviewOut]:
    """List care recipients with today's adherence percentage and task counts."""
    if circle_id is not None:
        await ensure_circle_access(db, current_member.id, circle_id)
        return await task_service.get_recipients_overview(
            db=db, utc_offset_minutes=utc_offset_minutes, circle_id=circle_id
        )

    circle_ids = await get_member_circle_ids(db, current_member.id)
    all_overviews = await task_service.get_recipients_overview(
        db=db, utc_offset_minutes=utc_offset_minutes, circle_id=None
    )
    return [
        o
        for o in all_overviews
        if o.recipient.circle_id is None or o.recipient.circle_id in circle_ids
    ]


@router.post(
    "/recipients",
    response_model=CareRecipientOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_recipient(
    payload: CareRecipientCreate,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> CareRecipientOut:
    """Create a new care recipient profile inside the specified circle."""
    target_circle_id = payload.circle_id
    if target_circle_id is not None:
        await ensure_circle_access(db, current_member.id, target_circle_id)
    else:
        circles = await get_member_circles(db, current_member.id)
        target_circle_id = circles[0].id if circles else None

    recipient = CareRecipient(
        circle_id=target_circle_id,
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
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> list[FamilyMemberOut]:
    """List family members in the authenticated caregiver's circle(s)."""
    if circle_id is not None:
        await ensure_circle_access(db, current_member.id, circle_id)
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
        circle_ids = await get_member_circle_ids(db, current_member.id)
        if circle_ids:
            stmt = (
                select(FamilyMember)
                .join(
                    CareCircleMembership,
                    CareCircleMembership.member_id == FamilyMember.id,
                )
                .where(CareCircleMembership.circle_id.in_(circle_ids))
                .distinct()
                .order_by(FamilyMember.id)
            )
        else:
            stmt = select(FamilyMember).where(FamilyMember.id == current_member.id)

    members = list((await db.execute(stmt)).scalars().all())
    out: list[FamilyMemberOut] = []
    for m in members:
        circles = await get_member_circles(db, m.id)
        out.append(
            build_member_out(m, circles, circles[0].id if circles else None)
        )
    return out


@router.post("/members/login", response_model=AuthTokenResponse)
async def login_member_compat(
    payload: MemberLoginRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    """Password-protected caregiver sign-in returning a JWT access token."""
    return await authenticate_member(db, payload)


@router.get("/members/{member_id}/circles", response_model=list[CareCircleOut])
async def list_member_circles(
    member_id: int,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> list[CareCircleOut]:
    """List all care circles the authenticated caregiver belongs to."""
    if current_member.id != member_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view your own care circles.",
        )
    circles = await get_member_circles(db, member_id)
    return [CareCircleOut.model_validate(c) for c in circles]


@router.get("/members/{member_id}/relations", response_model=list[MemberRelationOut])
async def list_member_relations(
    member_id: int,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> list[MemberRelationOut]:
    """Return saved per-profile relations for the authenticated caregiver."""
    if current_member.id != member_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view your own profile relations.",
        )
    stmt = select(MemberRecipientRelation).where(
        MemberRecipientRelation.member_id == member_id
    )
    return list((await db.execute(stmt)).scalars().all())


@router.put("/members/{member_id}/relations", response_model=MemberRelationOut)
async def set_member_relation(
    member_id: int,
    payload: MemberRelationUpsert,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> MemberRelationOut:
    """Save or update the authenticated caregiver's relation for a care profile."""
    if current_member.id != member_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update your own profile relations.",
        )
    await ensure_recipient_access(db, current_member.id, payload.recipient_id)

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
