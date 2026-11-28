from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import assistant, invites, members, tasks
from app.core.config import settings
from app.core.database import AsyncSessionLocal, init_db
from app.core.seed import seed_initial_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema and seed initial data on startup."""
    await init_db()
    async with AsyncSessionLocal() as session:
        await seed_initial_data(session)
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

app.include_router(members.router)
app.include_router(tasks.router)
app.include_router(assistant.router)
app.include_router(invites.router)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Simple liveness endpoint."""
    return {"status": "ok"}
