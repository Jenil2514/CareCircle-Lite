import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schema import CareCircle, CareCircleMembership, CareRecipient, FamilyMember


@pytest.mark.asyncio
async def test_member_register_and_login_creates_and_authenticates_member(
    anon_client: AsyncClient,
) -> None:
    """Registering creates a password-protected caregiver and returns a JWT; login verifies password."""
    reg_res = await anon_client.post(
        "/api/auth/register",
        json={"name": "Anita Sharma", "password": "secret-password-1"},
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["token_type"] == "bearer"
    assert reg_data["access_token"]
    created = reg_data["member"]
    assert created["name"] == "Anita Sharma"
    assert created["role"] == "Caregiver"
    assert created["avatar_color"].startswith("#")
    assert "password_hash" not in created

    # Logging in again with different casing and correct password returns same member
    login_res = await anon_client.post(
        "/api/auth/login",
        json={"name": "anita sharma", "password": "secret-password-1"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["member"]["id"] == created["id"]

    members_res = await anon_client.get(
        "/api/members",
        headers={"Authorization": f"Bearer {login_res.json()['access_token']}"},
    )
    assert members_res.status_code == 200
    names = [m["name"] for m in members_res.json()]
    assert names.count("Anita Sharma") == 1


@pytest.mark.asyncio
async def test_member_profile_relation_upsert_per_recipient(
    anon_client: AsyncClient,
) -> None:
    """Caregiver can set distinct one-time relations per care recipient profile."""
    reg_res = await anon_client.post(
        "/api/auth/register",
        json={"name": "Meera", "password": "meera-password"},
    )
    assert reg_res.status_code == 201
    token = reg_res.json()["access_token"]
    member_id = reg_res.json()["member"]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    recipients_res = await anon_client.get("/api/recipients", headers=headers)
    assert recipients_res.status_code == 200
    recipient_id = recipients_res.json()[0]["id"]

    # Initially no per-profile relation saved
    empty_res = await anon_client.get(
        f"/api/members/{member_id}/relations", headers=headers
    )
    assert empty_res.status_code == 200
    assert empty_res.json() == []

    # Save relation for this profile
    put_res = await anon_client.put(
        f"/api/members/{member_id}/relations",
        json={"recipient_id": recipient_id, "relation": "Granddaughter"},
        headers=headers,
    )
    assert put_res.status_code == 200
    assert put_res.json()["relation"] == "Granddaughter"
    assert put_res.json()["recipient_id"] == recipient_id

    list_res = await anon_client.get(
        f"/api/members/{member_id}/relations", headers=headers
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert list_res.json()[0]["relation"] == "Granddaughter"


@pytest.mark.asyncio
async def test_new_member_gets_blank_circle_unless_joining_via_invite(
    anon_client: AsyncClient, client: AsyncClient, db_session: AsyncSession
) -> None:
    """New members without an invite get a blank circle; invited members join the inviter's circle."""
    sharma_circle = CareCircle(name="Sharma Family Circle")
    db_session.add(sharma_circle)
    await db_session.flush()

    ravi = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Ravi"))
    ).scalar_one()
    recipient = (await db_session.execute(select(CareRecipient))).scalar_one()
    recipient.circle_id = sharma_circle.id
    db_session.add(CareCircleMembership(circle_id=sharma_circle.id, member_id=ravi.id))
    await db_session.commit()

    # 1) Brand-new user "Jenil" registers WITHOUT invite -> gets blank circle with 0 profiles
    jenil_res = await anon_client.post(
        "/api/auth/register",
        json={"name": "Jenil", "password": "jenil-password"},
    )
    assert jenil_res.status_code == 201
    jenil_token = jenil_res.json()["access_token"]
    jenil_circle_id = jenil_res.json()["member"]["circle_id"]
    assert jenil_circle_id is not None
    assert jenil_circle_id != sharma_circle.id

    jenil_profiles = await anon_client.get(
        f"/api/recipients/overview?circle_id={jenil_circle_id}",
        headers={"Authorization": f"Bearer {jenil_token}"},
    )
    assert jenil_profiles.status_code == 200
    assert jenil_profiles.json() == []

    # Jenil cannot view Sharma circle profiles
    forbidden_res = await anon_client.get(
        f"/api/recipients/overview?circle_id={sharma_circle.id}",
        headers={"Authorization": f"Bearer {jenil_token}"},
    )
    assert forbidden_res.status_code == 403

    # 2) Ravi generates an invite link for Sharma Family Circle
    invite_res = await client.post(
        "/api/invites",
        json={"created_by_id": ravi.id, "circle_id": sharma_circle.id},
    )
    assert invite_res.status_code == 201
    token = invite_res.json()["token"]

    # 3) Brand-new user "Meera" registers WITH invite_token -> joins Sharma Family Circle
    meera_res = await anon_client.post(
        "/api/auth/register",
        json={"name": "Meera", "password": "meera-password", "invite_token": token},
    )
    assert meera_res.status_code == 201
    meera_token = meera_res.json()["access_token"]
    assert meera_res.json()["member"]["circle_id"] == sharma_circle.id

    meera_profiles = await anon_client.get(
        f"/api/recipients/overview?circle_id={sharma_circle.id}",
        headers={"Authorization": f"Bearer {meera_token}"},
    )
    assert meera_profiles.status_code == 200
    assert len(meera_profiles.json()) == 1
    assert meera_profiles.json()[0]["recipient"]["name"] == "Eleanor Sharma"
