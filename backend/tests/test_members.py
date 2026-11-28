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
