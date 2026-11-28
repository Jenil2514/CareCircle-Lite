from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Declarative base for all SQLAlchemy ORM models."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session per request."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db() -> None:
    """Create database tables if they do not yet exist."""
    # Import models so metadata is populated before create_all
    from app.models import schema  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Ensure new nullable columns exist on pre-existing PostgreSQL volumes
        if conn.dialect.name == "postgresql":
            await conn.exec_driver_sql(
                "ALTER TABLE ai_assistant_logs "
                "ADD COLUMN IF NOT EXISTS recipient_id INTEGER REFERENCES care_recipients(id) ON DELETE SET NULL"
            )
            await conn.exec_driver_sql(
                "ALTER TABLE ai_assistant_logs "
                "ADD COLUMN IF NOT EXISTS scope VARCHAR(20) NOT NULL DEFAULT 'home'"
            )
