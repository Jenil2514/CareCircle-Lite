import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_member_login_onboarding_creates_and_reuses_member(
    client: AsyncClient,
) -> None:
    """Login by name creates a caregiver without requiring relation, and reuses existing records."""
    res1 = await client.post(
        "/api/members/login",
        json={"name": "Anita Sharma"},
    )
    assert res1.status_code == 200
    created = res1.json()
    assert created["name"] == "Anita Sharma"
    assert created["role"] == "Caregiver"
    assert created["avatar_color"].startswith("#")

    # Logging in again with different casing reuses the same member record
    res2 = await client.post(
        "/api/members/login",
        json={"name": "anita sharma"},
    )
    assert res2.status_code == 200
    assert res2.json()["id"] == created["id"]

    members_res = await client.get("/api/members")
    assert members_res.status_code == 200
    names = [m["name"] for m in members_res.json()]
    assert names.count("Anita Sharma") == 1


@pytest.mark.asyncio
async def test_member_profile_relation_upsert_per_recipient(
    client: AsyncClient,
) -> None:
    """Caregiver can set distinct one-time relations per care recipient profile."""
    login_res = await client.post("/api/members/login", json={"name": "Meera"})
    member_id = login_res.json()["id"]

    recipients_res = await client.get("/api/recipients")
    recipient_id = recipients_res.json()[0]["id"]

    # Initially no per-profile relation saved
    empty_res = await client.get(f"/api/members/{member_id}/relations")
    assert empty_res.status_code == 200
    assert empty_res.json() == []

    # Save relation for this profile
    put_res = await client.put(
        f"/api/members/{member_id}/relations",
        json={"recipient_id": recipient_id, "relation": "Granddaughter"},
    )
    assert put_res.status_code == 200
    assert put_res.json()["relation"] == "Granddaughter"
    assert put_res.json()["recipient_id"] == recipient_id

    list_res = await client.get(f"/api/members/{member_id}/relations")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert list_res.json()[0]["relation"] == "Granddaughter"


@pytest.mark.asyncio
async def test_new_member_gets_blank_circle_unless_joining_via_invite(
    client: AsyncClient, db_session
) -> None:
    """New members without an invite get a blank circle; invited members join the inviter's circle."""
    from sqlalchemy import select
    from app.models.schema import CareCircle, CareCircleMembership, CareRecipient, FamilyMember

    # Put seeded recipient in Ravi's circle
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

    # 1) Brand-new user "Jenil" logs in WITHOUT invite -> gets blank circle with 0 profiles
    jenil_res = await client.post("/api/members/login", json={"name": "Jenil"})
    assert jenil_res.status_code == 200
    jenil_circle_id = jenil_res.json()["circle_id"]
    assert jenil_circle_id is not None
    assert jenil_circle_id != sharma_circle.id

    jenil_profiles = await client.get(
        f"/api/recipients/overview?circle_id={jenil_circle_id}"
    )
    assert jenil_profiles.status_code == 200
    assert jenil_profiles.json() == []

    # 2) Ravi generates an invite link for Sharma Family Circle
    invite_res = await client.post(
        "/api/invites",
        json={"created_by_id": ravi.id, "circle_id": sharma_circle.id},
    )
    assert invite_res.status_code == 201
    token = invite_res.json()["token"]

    # 3) Brand-new user "Meera" logs in WITH invite_token -> joins Sharma Family Circle
    meera_res = await client.post(
        "/api/members/login",
        json={"name": "Meera", "invite_token": token},
    )
    assert meera_res.status_code == 200
    assert meera_res.json()["circle_id"] == sharma_circle.id

    meera_profiles = await client.get(
        f"/api/recipients/overview?circle_id={sharma_circle.id}"
    )
    assert meera_profiles.status_code == 200
    assert len(meera_profiles.json()) == 1
    assert meera_profiles.json()[0]["recipient"]["name"] == "Eleanor Sharma"
