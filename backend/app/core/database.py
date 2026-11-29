import asyncio
import logging
import os
import socket
from collections.abc import AsyncGenerator
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import settings

logger = logging.getLogger(__name__)


def _install_ipv4_preference() -> None:
    """Prefer IPv4 DNS results on serverless runtimes where outbound IPv6 is disabled."""
    orig_getaddrinfo = socket.getaddrinfo

    def ipv4_first_getaddrinfo(
        host: Any,
        port: Any,
        family: int = 0,
        type: int = 0,
        proto: int = 0,
        flags: int = 0,
    ) -> list[Any]:
        if family == 0:
            try:
                v4 = orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
                if v4:
                    return v4
            except socket.gaierror:
                pass
        return orig_getaddrinfo(host, port, family, type, proto, flags)

    socket.getaddrinfo = ipv4_first_getaddrinfo


def normalize_async_database_url(raw_url: str) -> tuple[str, dict[str, Any]]:
    """Convert standard postgres:// or postgresql:// URLs into asyncpg-compatible URLs.

    Managed Postgres providers (Vercel, Neon, Supabase, Render) often pass
    postgres:// or postgresql:// URLs with psycopg2-style query parameters like
    sslmode=require and channel_binding=require, which asyncpg rejects.
    """
    cleaned = raw_url.strip()
    parsed = urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    connect_args: dict[str, Any] = {}

    if scheme in ("postgres", "postgresql"):
        scheme = "postgresql+asyncpg"
    elif scheme != "postgresql+asyncpg":
        return cleaned, connect_args

    if parsed.query:
        kept_params: list[tuple[str, str]] = []
        for key, value in parse_qsl(parsed.query, keep_blank_values=True):
            lower_key = key.lower()
            if lower_key == "sslmode":
                if value.lower() in ("require", "verify-ca", "verify-full", "prefer"):
                    connect_args["ssl"] = "require"
                elif value.lower() == "disable":
                    connect_args["ssl"] = False
            elif lower_key == "channel_binding":
                continue
            else:
                kept_params.append((key, value))
        query = urlencode(kept_params)
    else:
        query = parsed.query

    normalized = urlunsplit((scheme, parsed.netloc, parsed.path, query, parsed.fragment))
    return normalized, connect_args


def get_sanitized_db_target(raw_url: str) -> str:
    """Return scheme://host:port/db without exposing credentials."""
    parsed = urlsplit(raw_url.strip())
    host = parsed.hostname or "unknown"
    port = f":{parsed.port}" if parsed.port else ""
    return f"{parsed.scheme}://{host}{port}{parsed.path}"


_raw_db_url = (
    os.environ.get("DATABASE_URL")
    or os.environ.get("POSTGRES_URL")
    or settings.database_url
)
_db_url, _connect_args = normalize_async_database_url(_raw_db_url)

_engine_kwargs: dict[str, Any] = {
    "echo": False,
    "pool_pre_ping": True,
    "connect_args": _connect_args,
}

if os.environ.get("VERCEL"):
    _install_ipv4_preference()
    # Disable statement cache for serverless/PgBouncer transaction poolers (e.g. port 6543)
    _connect_args.setdefault("statement_cache_size", 0)
    _engine_kwargs["poolclass"] = NullPool

engine = create_async_engine(_db_url, **_engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Declarative base for all SQLAlchemy ORM models."""


_db_initialized = False
_db_init_lock = asyncio.Lock()
_last_db_error: str | None = None


def get_db_status() -> dict[str, str | None]:
    """Return current DB initialization status and sanitized target."""
    return {
        "initialized": "true" if _db_initialized else "false",
        "target": get_sanitized_db_target(_db_url),
        "error": _last_db_error,
    }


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
            await conn.exec_driver_sql(
                "ALTER TABLE care_recipients "
                "ADD COLUMN IF NOT EXISTS circle_id INTEGER REFERENCES care_circles(id) ON DELETE CASCADE"
            )
            await conn.exec_driver_sql(
                "ALTER TABLE invite_links "
                "ADD COLUMN IF NOT EXISTS circle_id INTEGER REFERENCES care_circles(id) ON DELETE CASCADE"
            )
            await conn.exec_driver_sql(
                "ALTER TABLE ai_assistant_logs "
                "ADD COLUMN IF NOT EXISTS circle_id INTEGER REFERENCES care_circles(id) ON DELETE SET NULL"
            )
            await conn.exec_driver_sql(
                "ALTER TABLE family_members "
                "ADD COLUMN IF NOT EXISTS password_hash VARCHAR(255)"
            )
            await conn.exec_driver_sql(
                "ALTER TABLE family_members "
                "ADD COLUMN IF NOT EXISTS is_demo BOOLEAN NOT NULL DEFAULT FALSE"
            )


async def ensure_db_initialized() -> None:
    """Idempotently initialize schema and seed initial data once per process."""
    global _db_initialized, _last_db_error
    if _db_initialized:
        return

    async with _db_init_lock:
        if _db_initialized:
            return
        try:
            await init_db()
            from app.core.seed import seed_initial_data

            async with AsyncSessionLocal() as session:
                await seed_initial_data(session)
            _db_initialized = True
            _last_db_error = None
        except Exception as exc:
            _last_db_error = f"{type(exc).__name__}: {exc}"
            logger.exception(
                "Database initialization failed for target %s",
                get_sanitized_db_target(_db_url),
            )
            raise


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session per request."""
    await ensure_db_initialized()
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
