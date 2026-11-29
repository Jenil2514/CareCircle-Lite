from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.schema import CareRecipient, FamilyMember


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide an isolated in-memory async SQLite session for each test."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async with session_factory() as session:
        demo_hash = hash_password("care1234")
        recipient = CareRecipient(
            name="Eleanor Sharma",
            relationship_label="Mum",
            notes="Needs morning and evening BP medicine.",
        )
        ravi = FamilyMember(
            name="Ravi",
            role="Son",
            avatar_color="#2563EB",
            password_hash=demo_hash,
        )
        priya = FamilyMember(
            name="Priya",
            role="Daughter",
            avatar_color="#7C3AED",
            password_hash=demo_hash,
        )
        session.add_all([recipient, ravi, priya])
        await session.commit()
        await session.refresh(recipient)
        await session.refresh(ravi)
        await session.refresh(priya)

        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def anon_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provide an unauthenticated HTTPX AsyncClient wired to the FastAPI app."""

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provide an authenticated HTTPX AsyncClient (signed in as Ravi)."""
    from sqlalchemy import select

    ravi = (
        await db_session.execute(select(FamilyMember).where(FamilyMember.name == "Ravi"))
    ).scalar_one()
    token = create_access_token(ravi.id, ravi.name)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as ac:
        yield ac
    app.dependency_overrides.clear()
