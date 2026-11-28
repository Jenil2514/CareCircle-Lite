import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.schema import (
    CareCircle,
    CareCircleMembership,
    CareRecipient,
    FamilyMember,
    InviteLink,
)
from app.schemas.care import (
    CareCircleOut,
    InviteAcceptOut,
    InviteAcceptRequest,
    InviteCreateRequest,
    InviteOut,
    InviteValidateOut,
)
from app.services.task_service import ensure_utc

router = APIRouter(prefix="/api/invites", tags=["invites"])


@router.post("", response_model=InviteOut, status_code=status.HTTP_201_CREATED)
async def create_invite_link(
    payload: InviteCreateRequest,
    db: AsyncSession = Depends(get_db),
) -> InviteOut:
    """Generate a shareable 7-day invite link scoped to the inviter's care circle."""
    created_by_name: str | None = None
    if payload.created_by_id is not None:
        member = await db.get(FamilyMember, payload.created_by_id)
        if member is not None:
            created_by_name = member.name

    recipient_name: str | None = None
    recipient_id = payload.recipient_id
    circle_id = payload.circle_id

    if recipient_id is not None:
        recipient = await db.get(CareRecipient, recipient_id)
        if recipient is not None:
            recipient_name = f"{recipient.relationship_label} ({recipient.name})"
            if circle_id is None:
                circle_id = recipient.circle_id
        else:
            recipient_id = None

    if circle_id is None and payload.created_by_id is not None:
        membership = (
            await db.execute(
                select(CareCircleMembership)
                .where(CareCircleMembership.member_id == payload.created_by_id)
                .order_by(CareCircleMembership.id)
            )
        ).scalars().first()
        if membership is not None:
            circle_id = membership.circle_id

    circle_name: str | None = None
    if circle_id is not None:
        circle = await db.get(CareCircle, circle_id)
        if circle is not None:
            circle_name = circle.name

    token = secrets.token_urlsafe(12)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    invite = InviteLink(
        token=token,
        circle_id=circle_id,
        created_by_id=payload.created_by_id,
        recipient_id=recipient_id,
        suggested_relation=(
            payload.suggested_relation.strip()
            if payload.suggested_relation
            else None
        ),
        expires_at=expires_at,
    )
    db.add(invite)
    await db.commit()

    return InviteOut(
        token=token,
        invite_path=f"/?invite={token}",
        circle_id=circle_id,
        circle_name=circle_name,
        created_by_name=created_by_name,
        recipient_id=recipient_id,
        recipient_name=recipient_name,
        suggested_relation=invite.suggested_relation,
        expires_at=expires_at,
    )


@router.get("/{token}", response_model=InviteValidateOut)
async def validate_invite_link(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> InviteValidateOut:
    """Validate an invite token and return inviter, circle, and target profile metadata."""
    stmt = (
        select(InviteLink)
        .options(
            selectinload(InviteLink.created_by),
            selectinload(InviteLink.recipient),
        )
        .where(InviteLink.token == token)
    )
    invite = (await db.execute(stmt)).scalar_one_or_none()
    if invite is None:
        return InviteValidateOut(valid=False, token=token)

    is_valid = ensure_utc(invite.expires_at) > datetime.now(timezone.utc)
    circle_name: str | None = None
    if invite.circle_id is not None:
        circle = await db.get(CareCircle, invite.circle_id)
        if circle is not None:
            circle_name = circle.name

    return InviteValidateOut(
        valid=is_valid,
        token=token,
        circle_id=invite.circle_id,
        circle_name=circle_name,
        created_by_name=invite.created_by.name if invite.created_by else None,
        recipient=invite.recipient,
        suggested_relation=invite.suggested_relation,
        expires_at=invite.expires_at,
    )


@router.post("/{token}/accept", response_model=InviteAcceptOut)
async def accept_invite_link(
    token: str,
    payload: InviteAcceptRequest,
    db: AsyncSession = Depends(get_db),
) -> InviteAcceptOut:
    """Add an already signed-in member into the invited CareCircle."""
    invite = (
        await db.execute(select(InviteLink).where(InviteLink.token == token))
    ).scalar_one_or_none()
    if invite is None or ensure_utc(invite.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invite link is invalid or expired.",
        )

    if invite.circle_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invite link is not linked to a care circle.",
        )

    circle = await db.get(CareCircle, invite.circle_id)
    if circle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target care circle not found.",
        )

    member = await db.get(FamilyMember, payload.member_id)
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Family member not found.",
        )

    existing_membership = (
        await db.execute(
            select(CareCircleMembership).where(
                CareCircleMembership.circle_id == circle.id,
                CareCircleMembership.member_id == member.id,
            )
        )
    ).scalar_one_or_none()
    if existing_membership is None:
        db.add(CareCircleMembership(circle_id=circle.id, member_id=member.id))
        await db.commit()

    return InviteAcceptOut(
        circle=CareCircleOut.model_validate(circle),
        recipient_id=invite.recipient_id,
    )
