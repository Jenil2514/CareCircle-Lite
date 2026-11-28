import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schema import CareRecipient, FamilyMember


@pytest.mark.asyncio
async def test_create_and_validate_invite_link(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Creating an invite link returns a token that validates with inviter and profile info."""
    ravi = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Ravi"))
    ).scalar_one()
    recipient = (await db_session.execute(select(CareRecipient))).scalar_one()

    create_res = await client.post(
        "/api/invites",
        json={
            "created_by_id": ravi.id,
            "recipient_id": recipient.id,
            "suggested_relation": "Sister",
        },
    )
    assert create_res.status_code == 201
    invite = create_res.json()
    assert invite["token"]
    assert invite["invite_path"] == f"/?invite={invite['token']}"
    assert invite["created_by_name"] == "Ravi"
    assert invite["suggested_relation"] == "Sister"

    validate_res = await client.get(f"/api/invites/{invite['token']}")
    assert validate_res.status_code == 200
    validated = validate_res.json()
    assert validated["valid"] is True
    assert validated["created_by_name"] == "Ravi"
    assert validated["recipient"]["id"] == recipient.id
    assert validated["suggested_relation"] == "Sister"

    invalid_res = await client.get("/api/invites/nonexistent-token")
    assert invalid_res.status_code == 200
    assert invalid_res.json()["valid"] is False
