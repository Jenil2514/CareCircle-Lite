from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import assistant, auth, invites, members, tasks
from app.core.config import settings
from app.core.database import ensure_db_initialized, get_db_status


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Attempt schema initialization and seed on startup without crashing serverless boot."""
    try:
        await ensure_db_initialized()
    except Exception:
        # Error is logged and exposed cleanly via /health; requests will retry ensure_db_initialized()
        pass
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(members.router)
app.include_router(tasks.router)
app.include_router(assistant.router)
app.include_router(invites.router)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str | None]:
    """Liveness and database connectivity status endpoint."""
    status = get_db_status()
    return {
        "status": "ok" if status["initialized"] == "true" else "degraded",
        **status,
    }


@app.get("/api/health", tags=["health"])
async def api_health_check() -> dict[str, str | None]:
    """Health check reachable under /api/health behind the Vercel service rewrite."""
    try:
        await ensure_db_initialized()
    except Exception:
        pass
    status = get_db_status()
    return {
        "status": "ok" if status["initialized"] == "true" else "degraded",
        **status,
    }
