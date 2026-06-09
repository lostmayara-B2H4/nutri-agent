"""Query router — protected, logs to query_log table."""
from __future__ import annotations

import time
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models.query_log import QueryLog
from backend.models.user import User

router = APIRouter(tags=["query"])


class QueryRequest(BaseModel):
    question: str
    ticker: Optional[str] = None
    history: bool = False
    k: int = 10


class QueryResponse(BaseModel):
    query_id: uuid.UUID
    answer: str
    sources: list[dict]
    model_used: str
    latency_ms: float


@router.post("/query", response_model=QueryResponse)
async def query(
    req: QueryRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from agents.narrative_agent import answer_question

    t0 = time.perf_counter()
    try:
        result = await answer_question(
            question=req.question,
            ticker=req.ticker,
            use_history=req.history,
            k=req.k,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    latency_ms = (time.perf_counter() - t0) * 1000

    log = QueryLog(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        question=req.question,
        answer=result.narrative,
        model_used=result.model_used,
        latency_ms=round(latency_ms, 1),
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)

    return QueryResponse(
        query_id=log.id,
        answer=result.narrative,
        sources=result.sources,
        model_used=result.model_used,
        latency_ms=round(latency_ms, 1),
    )
