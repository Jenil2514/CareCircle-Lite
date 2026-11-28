import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.schema import CareRecipient, FamilyMember, InviteLink
from app.schemas.care import InviteCreateRequest, InviteOut, InviteValidateOut
from app.services.task_service import ensure_utc

router = APIRouter(prefix="/api/invites", tags=["invites"])


@router.post("", response_model=InviteOut, status_code=status.HTTP_201_CREATED)
async def create_invite_link(
    payload: InviteCreateRequest,
    db: AsyncSession = Depends(get_db),
) -> InviteOut:
    """Generate a shareable 7-day invite link for family members."""
    created_by_name: str | None = None
    if payload.created_by_id is not None:
        member = await db.get(FamilyMember, payload.created_by_id)
        if member is not None:
            created_by_name = member.name

    recipient_name: str | None = None
    recipient_id = payload.recipient_id
    if recipient_id is not None:
        recipient = await db.get(CareRecipient, recipient_id)
        if recipient is not None:
            recipient_name = f"{recipient.relationship_label} ({recipient.name})"
        else:
            recipient_id = None

    token = secrets.token_urlsafe(12)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    invite = InviteLink(
        token=token,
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
    """Validate an invite token and return inviter & target profile metadata."""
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
    return InviteValidateOut(
        valid=is_valid,
        token=token,
        created_by_name=invite.created_by.name if invite.created_by else None,
        recipient=invite.recipient,
        suggested_relation=invite.suggested_relation,
        expires_at=invite.expires_at,
    )
