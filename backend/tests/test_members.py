import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_member_login_onboarding_creates_and_reuses_member(
    client: AsyncClient,
) -> None:
    """Onboarding creates a member with relation, and re-login updates relation without duplicating."""
    res1 = await client.post(
        "/api/members/login",
        json={"name": "Anita Sharma", "relation": "Daughter-in-law"},
    )
    assert res1.status_code == 200
    created = res1.json()
    assert created["name"] == "Anita Sharma"
    assert created["relation"] == "Daughter-in-law"
    assert created["role"] == "Daughter-in-law"
    assert created["avatar_color"].startswith("#")

    # Logging in again with different casing reuses the same member record
    res2 = await client.post(
        "/api/members/login",
        json={"name": "anita sharma", "relation": "Primary Caregiver"},
    )
    assert res2.status_code == 200
    reused = res2.json()
    assert reused["id"] == created["id"]
    assert reused["relation"] == "Primary Caregiver"

    members_res = await client.get("/api/members")
    assert members_res.status_code == 200
    names = [m["name"] for m in members_res.json()]
    assert names.count("Anita Sharma") == 1
