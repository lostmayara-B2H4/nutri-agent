"""FastAPI application — NutriAgent v2.0."""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from config.settings import settings

logger = logging.getLogger(__name__)

STATIC_DIR = "frontend/dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("NutriAgent API v2 starting up")
    try:
        from backend.database import create_tables
        await create_tables()
    except Exception as exc:
        logger.warning("DB table creation failed (non-fatal): %s", exc)

    try:
        from pipeline.vector_store import get_vector_store
        get_vector_store()
    except Exception as exc:
        logger.warning("ChromaDB pre-warm failed (non-fatal): %s", exc)

    yield
    logger.info("NutriAgent API shutting down")


app = FastAPI(
    title="NutriAgent",
    description="Investment research AI co-pilot",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ────────────────────────────────────────────────────────────────────
from backend.routers.health import router as health_router
from backend.routers.auth import router as auth_router
from backend.routers.query import router as query_router
from backend.routers.ingest import router as ingest_router
from backend.routers.admin import router as admin_router

app.include_router(health_router)
app.include_router(auth_router, prefix="/auth")
app.include_router(query_router, prefix="/api")
app.include_router(ingest_router, prefix="/api")
app.include_router(admin_router, prefix="/api")

# ── Serve React frontend (SPA) ─────────────────────────────────────────────────
if os.path.exists(STATIC_DIR):
    assets_dir = os.path.join(STATIC_DIR, "assets")
    if os.path.exists(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        index = os.path.join(STATIC_DIR, "index.html")
        return FileResponse(index)
