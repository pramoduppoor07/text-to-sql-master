"""FastAPI application entrypoint.

Run with:  uvicorn app.main:app --reload
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.api.routes import router
from app.config import settings
from data.seed import ensure_database

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    created = ensure_database(settings.resolved_database_path)
    state = " (newly seeded)" if created else ""
    print(f"Database ready at {settings.resolved_database_path}{state}")
    yield


app = FastAPI(
    title="Self-Correcting Text-to-SQL Agent",
    description=(
        "Ask natural-language questions; the agent writes SQL, validates it, "
        "executes it read-only, and repairs its own mistakes."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(router)


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
