from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_member,
    hash_password,
    verify_password,
)
from app.models.schema import (
    CareCircle,
    CareCircleMembership,
    FamilyMember,
    InviteLink,
)
from app.schemas.care import (
    AuthTokenResponse,
    CareCircleOut,
    ChangePasswordRequest,
    DemoLoginRequest,
    DemoUserOut,
    FamilyMemberOut,
    MemberLoginRequest,
    MemberRegisterRequest,
)
from app.services import task_service

router = APIRouter(prefix="/api/auth", tags=["auth"])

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


async def get_member_circles(db: AsyncSession, member_id: int) -> list[CareCircle]:
    """Return all care circles a member belongs to, ordered by ID."""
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


def build_member_out(
    member: FamilyMember, circles: list[CareCircle], active_circle_id: int | None
) -> FamilyMemberOut:
    """Serialize a FamilyMember with circle memberships (excluding password_hash)."""
    return FamilyMemberOut(
        id=member.id,
        name=member.name,
        role=member.role,
        relation=member.relation,
        avatar_color=member.avatar_color,
        circle_id=active_circle_id,
        circles=[CareCircleOut.model_validate(c) for c in circles],
    )


async def _resolve_invited_circle_id(
    db: AsyncSession, invite_token: str | None
) -> int | None:
    if not invite_token:
        return None
    invite = (
        await db.execute(
            select(InviteLink).where(InviteLink.token == invite_token)
        )
    ).scalar_one_or_none()
    if invite is not None and invite.circle_id is not None:
        if task_service.ensure_utc(invite.expires_at) > datetime.now(timezone.utc):
            return invite.circle_id
    return None


def _validate_password_bytes(password: str) -> None:
    if len(password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must not exceed 72 bytes.",
        )


async def authenticate_member(
    db: AsyncSession, payload: MemberLoginRequest
) -> AuthTokenResponse:
    """Authenticate an existing family member with name + password and issue a JWT."""
    clean_name = payload.name.strip()
    if not clean_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Name is required.",
        )
    _validate_password_bytes(payload.password)

    stmt = select(FamilyMember).where(
        func.lower(FamilyMember.name) == clean_name.lower()
    )
    member = (await db.execute(stmt)).scalar_one_or_none()
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid name or password.",
        )

    if member.password_hash is None:
        # One-time migration for pre-password legacy accounts
        if len(payload.password) < 6:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please choose a password of at least 6 characters to secure your account.",
            )
        member.password_hash = hash_password(payload.password)
    elif not verify_password(payload.password, member.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid name or password.",
        )

    clean_relation = payload.relation.strip() if payload.relation else None
    if clean_relation:
        member.role = clean_relation

    invited_circle_id = await _resolve_invited_circle_id(db, payload.invite_token)
    circles = await get_member_circles(db, member.id)
    if invited_circle_id is not None and not any(
        c.id == invited_circle_id for c in circles
    ):
        db.add(CareCircleMembership(circle_id=invited_circle_id, member_id=member.id))
        await db.commit()
        circles = await get_member_circles(db, member.id)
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
    token = create_access_token(member.id, member.name)
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        member=build_member_out(member, circles, active_circle_id),
    )


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_member(
    payload: MemberRegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    """Register a new password-protected caregiver account and return a JWT."""
    clean_name = payload.name.strip()
    if not clean_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Name is required.",
        )
    _validate_password_bytes(payload.password)

    existing = (
        await db.execute(
            select(FamilyMember).where(
                func.lower(FamilyMember.name) == clean_name.lower()
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this name already exists. Please sign in.",
        )

    clean_relation = payload.relation.strip() if payload.relation else None
    invited_circle_id = await _resolve_invited_circle_id(db, payload.invite_token)

    total_members = (
        await db.execute(select(func.count()).select_from(FamilyMember))
    ).scalar_one()
    color = AVATAR_PALETTE[total_members % len(AVATAR_PALETTE)]

    new_member = FamilyMember(
        name=clean_name,
        role=clean_relation or "Caregiver",
        avatar_color=color,
        password_hash=hash_password(payload.password),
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

    circles = await get_member_circles(db, new_member.id)
    token = create_access_token(new_member.id, new_member.name)
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        member=build_member_out(new_member, circles, target_circle_id),
    )


@router.post("/login", response_model=AuthTokenResponse)
async def login_member(
    payload: MemberLoginRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    """Sign in with caregiver name and password and receive a JWT access token."""
    return await authenticate_member(db, payload)


@router.get("/me", response_model=FamilyMemberOut)
async def get_me(
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> FamilyMemberOut:
    """Return the currently authenticated caregiver profile and their circles."""
    circles = await get_member_circles(db, current_member.id)
    return build_member_out(
        current_member, circles, circles[0].id if circles else None
    )


@router.post("/change-password", status_code=status.HTTP_200_OK)
async def change_password(
    payload: ChangePasswordRequest,
    current_member: FamilyMember = Depends(get_current_member),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Update the authenticated caregiver's password after verifying current password."""
    _validate_password_bytes(payload.new_password)
    if current_member.password_hash is not None and not verify_password(
        payload.current_password, current_member.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )
    current_member.password_hash = hash_password(payload.new_password)
    current_member.is_demo = False
    await db.commit()
    return {"message": "Password updated successfully."}


@router.get("/demo-users", response_model=list[DemoUserOut])
async def list_demo_users(
    db: AsyncSession = Depends(get_db),
) -> list[DemoUserOut]:
    """Return seeded demo caregivers available for one-tap quick login."""
    stmt = (
        select(FamilyMember)
        .where(FamilyMember.is_demo.is_(True))
        .order_by(FamilyMember.id)
    )
    return list((await db.execute(stmt)).scalars().all())


@router.post("/demo-login", response_model=AuthTokenResponse)
async def demo_quick_login(
    payload: DemoLoginRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    """Issue a JWT access token for a designated demo caregiver account."""
    member = await db.get(FamilyMember, payload.member_id)
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demo user not found.",
        )
    if not member.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Quick login is only enabled for demo accounts. Please sign in with your password.",
        )

    invited_circle_id = await _resolve_invited_circle_id(db, payload.invite_token)
    circles = await get_member_circles(db, member.id)
    if invited_circle_id is not None and not any(
        c.id == invited_circle_id for c in circles
    ):
        db.add(CareCircleMembership(circle_id=invited_circle_id, member_id=member.id))
        await db.commit()
        circles = await get_member_circles(db, member.id)
    elif not circles:
        new_circle = CareCircle(name=f"{member.name}'s Care Circle")
        db.add(new_circle)
        await db.flush()
        db.add(CareCircleMembership(circle_id=new_circle.id, member_id=member.id))
        await db.commit()
        circles = [new_circle]

    active_circle_id = (
        invited_circle_id
        if invited_circle_id is not None
        else (circles[0].id if circles else None)
    )
    token = create_access_token(member.id, member.name)
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        member=build_member_out(member, circles, active_circle_id),
    )
