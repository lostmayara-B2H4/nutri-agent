"""Ingest router — trigger ingestion, list runs."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.dependencies import get_current_user, require_analyst_or_admin
from backend.models.ingestion_run import IngestionRun
from backend.models.user import User

router = APIRouter(tags=["ingest"])


class RunOut(BaseModel):
    id: uuid.UUID
    source_type: str
    status: str
    items_ingested: int
    error_msg: Optional[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]

    class Config:
        from_attributes = True


class IngestTriggerResponse(BaseModel):
    run_id: uuid.UUID
    status: str
    items_ingested: int
    errors: int


async def _run_email_ingest(db: AsyncSession, tenant_id: uuid.UUID) -> tuple[int, int, Optional[str]]:
    from collectors.email_collector import ingest_emails
    try:
        result = await ingest_emails()
        return result.get("ingested", 0), result.get("errors", 0), None
    except Exception as exc:
        return 0, 1, str(exc)


async def _run_news_ingest(db: AsyncSession, tenant_id: uuid.UUID) -> tuple[int, int, Optional[str]]:
    from collectors.news_collector import NewsCollector
    from pipeline.data_lake import get_data_lake
    from pipeline.embedder import get_embedder
    from pipeline.vector_store import get_vector_store

    collector = NewsCollector()
    items = await collector.collect()
    embedder = await get_embedder()
    store = get_vector_store()
    lake = get_data_lake()

    ingested = 0
    errors = 0
    for item in items:
        try:
            doc = {
                "id": item.id,
                "text": item.text,
                "source": item.source,
                "ticker": item.ticker,
                "category": item.category,
                "timestamp": item.published_at.isoformat(),
                "metadata": item.metadata,
            }
            lake.store(doc)
            embedding = embedder.embed_document(doc)
            store.add_document(doc, embedding)
            ingested += 1
        except Exception as exc:
            errors += 1
    return ingested, errors, None


async def _trigger(source: str, db: AsyncSession, user: User) -> IngestTriggerResponse:
    run = IngestionRun(tenant_id=user.tenant_id, source_type=source, status="running")
    db.add(run)
    await db.flush()

    if source == "email":
        ingested, errors, err_msg = await _run_email_ingest(db, user.tenant_id)
    else:
        ingested, errors, err_msg = await _run_news_ingest(db, user.tenant_id)

    run.status = "failed" if err_msg else "success"
    run.items_ingested = ingested
    run.error_msg = err_msg
    run.finished_at = datetime.now(timezone.utc)
    await db.commit()

    return IngestTriggerResponse(
        run_id=run.id,
        status=run.status,
        items_ingested=ingested,
        errors=errors,
    )


@router.post("/ingest/email", response_model=IngestTriggerResponse)
async def ingest_email(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst_or_admin),
):
    return await _trigger("email", db, current_user)


@router.post("/ingest/news", response_model=IngestTriggerResponse)
async def ingest_news(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst_or_admin),
):
    return await _trigger("news", db, current_user)


@router.get("/ingest/runs", response_model=list[RunOut])
async def list_runs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    offset = (page - 1) * page_size
    result = await db.execute(
        select(IngestionRun)
        .where(IngestionRun.tenant_id == current_user.tenant_id)
        .order_by(desc(IngestionRun.started_at))
        .offset(offset)
        .limit(page_size)
    )
    return result.scalars().all()


@router.get("/ingest/runs/{run_id}", response_model=RunOut)
async def get_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(IngestionRun).where(
            IngestionRun.id == run_id,
            IngestionRun.tenant_id == current_user.tenant_id,
        )
    )
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run
