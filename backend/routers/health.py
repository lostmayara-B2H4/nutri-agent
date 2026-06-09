"""Health check router."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: str
    version: str
    db: str
    ollama: str
    chroma: str


@router.get("/health", response_model=HealthResponse)
async def health(db: AsyncSession = Depends(get_db)):
    # DB check
    try:
        await db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as exc:
        db_status = f"error: {exc}"

    # Ollama check
    try:
        import httpx
        from config.settings import settings
        async with httpx.AsyncClient(timeout=2) as client:
            r = await client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
            ollama_status = "ok" if r.status_code == 200 else f"error: {r.status_code}"
    except Exception as exc:
        ollama_status = f"error: {exc}"

    # ChromaDB check
    try:
        from pipeline.vector_store import get_vector_store
        store = get_vector_store()
        store.count()
        chroma_status = "ok"
    except Exception as exc:
        chroma_status = f"error: {exc}"

    return HealthResponse(
        status="ok",
        version="2.0.0",
        db=db_status,
        ollama=ollama_status,
        chroma=chroma_status,
    )
