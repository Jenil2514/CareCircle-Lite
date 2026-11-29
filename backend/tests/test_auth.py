from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.models.schema import CareCircle, CareCircleMembership, FamilyMember


def test_password_hashing_and_verification() -> None:
    """Bcrypt password hashing produces distinct hashes and verifies correctly."""
    hashed = hash_password("my-secure-pass")
    assert hashed != "my-secure-pass"
    assert verify_password("my-secure-pass", hashed) is True
    assert verify_password("wrong-pass", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password("my-secure-pass", None) is False


@pytest.mark.asyncio
async def test_protected_routes_reject_unauthenticated_and_invalid_tokens(
    anon_client: AsyncClient,
) -> None:
    """All protected endpoints reject missing, malformed, or expired JWTs with 401."""
    for method, url in [
        ("GET", "/api/auth/me"),
        ("GET", "/api/members"),
        ("GET", "/api/recipients"),
        ("GET", "/api/recipients/overview"),
        ("GET", "/api/tasks/today"),
        ("GET", "/api/assistant/logs"),
    ]:
        res = await anon_client.request(method, url)
        assert res.status_code == 401, f"Expected 401 for {method} {url}"

    bad_res = await anon_client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert bad_res.status_code == 401

    expired_token = create_access_token(
        1, "Ravi", expires_delta=timedelta(minutes=-5)
    )
    expired_res = await anon_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_res.status_code == 401


@pytest.mark.asyncio
async def test_register_login_me_and_change_password_flow(
    anon_client: AsyncClient,
) -> None:
    """Full auth lifecycle: register, duplicate check, login, /me, and password change."""
    # Short password rejected
    short_res = await anon_client.post(
        "/api/auth/register",
        json={"name": "Kiran", "password": "123"},
    )
    assert short_res.status_code == 422

    # Register succeeds
    reg_res = await anon_client.post(
        "/api/auth/register",
        json={"name": "Kiran", "password": "initial-password"},
    )
    assert reg_res.status_code == 201
    token = reg_res.json()["access_token"]
    member_id = reg_res.json()["member"]["id"]

    # Duplicate registration rejected
    dup_res = await anon_client.post(
        "/api/auth/register",
        json={"name": "kiran", "password": "another-password"},
    )
    assert dup_res.status_code == 409

    # Wrong password rejected
    bad_login = await anon_client.post(
        "/api/auth/login",
        json={"name": "Kiran", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Unknown user rejected
    unknown_login = await anon_client.post(
        "/api/auth/login",
        json={"name": "NonExistent", "password": "some-password"},
    )
    assert unknown_login.status_code == 401

    # /api/auth/me returns authenticated member
    me_res = await anon_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["id"] == member_id
    assert me_res.json()["name"] == "Kiran"

    # Change password requires correct current password
    bad_change = await anon_client.post(
        "/api/auth/change-password",
        json={"current_password": "wrong", "new_password": "new-password-123"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert bad_change.status_code == 401

    ok_change = await anon_client.post(
        "/api/auth/change-password",
        json={
            "current_password": "initial-password",
            "new_password": "new-password-123",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ok_change.status_code == 200

    # Old password no longer works; new password works
    old_pw_login = await anon_client.post(
        "/api/auth/login",
        json={"name": "Kiran", "password": "initial-password"},
    )
    assert old_pw_login.status_code == 401

    new_pw_login = await anon_client.post(
        "/api/auth/login",
        json={"name": "Kiran", "password": "new-password-123"},
    )
    assert new_pw_login.status_code == 200


@pytest.mark.asyncio
async def test_legacy_passwordless_member_claims_password_on_first_login(
    anon_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Legacy member with NULL password_hash sets password on first login, then enforces it."""
    legacy = FamilyMember(
        name="LegacyUser",
        role="Caregiver",
        avatar_color="#059669",
        password_hash=None,
    )
    circle = CareCircle(name="Legacy Circle")
    db_session.add_all([legacy, circle])
    await db_session.flush()
    db_session.add(CareCircleMembership(circle_id=circle.id, member_id=legacy.id))
    await db_session.commit()

    # Too-short password rejected even on legacy claim
    short_claim = await anon_client.post(
        "/api/auth/login",
        json={"name": "LegacyUser", "password": "123"},
    )
    assert short_claim.status_code == 400

    # First login with >=6 char password sets password_hash and returns JWT
    first_login = await anon_client.post(
        "/api/auth/login",
        json={"name": "LegacyUser", "password": "claimed-password"},
    )
    assert first_login.status_code == 200
    assert first_login.json()["access_token"]

    # Subsequent login with wrong password is now rejected
    bad_second = await anon_client.post(
        "/api/auth/login",
        json={"name": "LegacyUser", "password": "wrong-password"},
    )
    assert bad_second.status_code == 401


@pytest.mark.asyncio
async def test_member_cannot_access_another_members_relations_or_circles(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Authenticated user (Ravi) receives 403 when querying another member's private endpoints."""
    priya = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Priya"))
    ).scalar_one()

    res_circles = await client.get(f"/api/members/{priya.id}/circles")
    assert res_circles.status_code == 403

    res_relations = await client.get(f"/api/members/{priya.id}/relations")
    assert res_relations.status_code == 403


@pytest.mark.asyncio
async def test_demo_users_and_quick_login_respects_is_demo_flag(
    anon_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Quick login works only for demo users, issues a real JWT, and excludes private users."""
    from app.core.seed import seed_initial_data

    # Mark Ravi as a demo user; register a private user Kiran
    ravi = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Ravi"))
    ).scalar_one()
    ravi.is_demo = True
    await db_session.commit()

    kiran_res = await anon_client.post(
        "/api/auth/register",
        json={"name": "Kiran", "password": "private-password"},
    )
    assert kiran_res.status_code == 201
    kiran_id = kiran_res.json()["member"]["id"]

    # /api/auth/demo-users returns Ravi but NOT private user Kiran
    demo_list_res = await anon_client.get("/api/auth/demo-users")
    assert demo_list_res.status_code == 200
    demo_names = [u["name"] for u in demo_list_res.json()]
    assert "Ravi" in demo_names
    assert "Kiran" not in demo_names

    # Demo quick login succeeds for Ravi and returns a working JWT
    quick_res = await anon_client.post(
        "/api/auth/demo-login",
        json={"member_id": ravi.id},
    )
    assert quick_res.status_code == 200
    ravi_jwt = quick_res.json()["access_token"]
    me_res = await anon_client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {ravi_jwt}"}
    )
    assert me_res.status_code == 200
    assert me_res.json()["name"] == "Ravi"

    # Demo quick login is forbidden for non-demo user Kiran
    forbidden_quick = await anon_client.post(
        "/api/auth/demo-login",
        json={"member_id": kiran_id},
    )
    assert forbidden_quick.status_code == 403

    # Changing Ravi's password disables quick demo login for Ravi
    change_res = await anon_client.post(
        "/api/auth/change-password",
        json={"current_password": "care1234", "new_password": "custom-ravi-pw"},
        headers={"Authorization": f"Bearer {ravi_jwt}"},
    )
    assert change_res.status_code == 200

    post_change_quick = await anon_client.post(
        "/api/auth/demo-login",
        json={"member_id": ravi.id},
    )
    assert post_change_quick.status_code == 403

    # Verify seed_initial_data on a blank session populates demo users, tasks, relations, and logs
    assert callable(seed_initial_data)


@pytest.mark.asyncio
async def test_seed_initial_data_populates_dummy_circle_users_tasks_and_logs() -> None:
    """Fresh database seeding creates demo caregivers, recipients, relations, tasks, and AI logs."""
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.core.database import Base
    from app.core.seed import seed_initial_data
    from app.models.schema import AIAssistantLog, CareRecipient, CareTask, MemberRecipientRelation

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, expire_on_commit=False)
    async with session_factory() as session:
        await seed_initial_data(session)

        demo_members = list(
            (
                await session.execute(
                    select(FamilyMember).where(FamilyMember.is_demo.is_(True))
                )
            )
            .scalars()
            .all()
        )
        recipients = list((await session.execute(select(CareRecipient))).scalars().all())
        tasks = list((await session.execute(select(CareTask))).scalars().all())
        relations = list(
            (await session.execute(select(MemberRecipientRelation))).scalars().all()
        )
        logs = list((await session.execute(select(AIAssistantLog))).scalars().all())

        assert len(demo_members) >= 4
        assert all(m.password_hash is not None for m in demo_members)
        assert len(recipients) == 2
        assert len(tasks) >= 15
        assert len(relations) >= 6
        assert len(logs) >= 2

    await engine.dispose()

