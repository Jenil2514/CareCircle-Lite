from app.core.database import normalize_async_database_url


def test_normalize_neon_or_vercel_postgres_url() -> None:
    raw = "postgres://user:pass@ep-demo.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    url, connect_args = normalize_async_database_url(raw)
    assert url == "postgresql+asyncpg://user:pass@ep-demo.us-east-2.aws.neon.tech/neondb"
    assert connect_args == {"ssl": "require"}


def test_normalize_standard_postgresql_url() -> None:
    raw = "postgresql://careuser:carepass@db.example.com:5432/carecircle"
    url, connect_args = normalize_async_database_url(raw)
    assert url == "postgresql+asyncpg://careuser:carepass@db.example.com:5432/carecircle"
    assert connect_args == {}


def test_preserve_existing_asyncpg_and_sqlite_urls() -> None:
    pg_url, pg_args = normalize_async_database_url(
        "postgresql+asyncpg://careuser:carepass@db:5432/carecircle"
    )
    assert pg_url == "postgresql+asyncpg://careuser:carepass@db:5432/carecircle"
    assert pg_args == {}

    sqlite_url, sqlite_args = normalize_async_database_url(
        "sqlite+aiosqlite:///./local.db"
    )
    assert sqlite_url == "sqlite+aiosqlite:///./local.db"
    assert sqlite_args == {}
