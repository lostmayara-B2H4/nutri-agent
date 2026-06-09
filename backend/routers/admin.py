"""Admin router — user management and stats."""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.dependencies import require_admin, get_current_user
from backend.models.user import User
from backend.models.document import Document
from backend.models.query_log import QueryLog
from backend.models.ingestion_run import IngestionRun
from backend.auth import hash_password

router = APIRouter(tags=["admin"])


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool

    class Config:
        from_attributes = True


class CreateUserRequest(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    role: str = "viewer"


class PatchUserRequest(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None
    full_name: Optional[str] = None


class StatsResponse(BaseModel):
    queries_today: int
    queries_total: int
    documents_total: int
    ingestions_total: int
    cost_estimate_usd: float


@router.get("/admin/users", response_model=list[UserOut])
async def list_users(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(
        select(User).where(User.tenant_id == current_user.tenant_id)
    )
    return result.scalars().all()


@router.post("/admin/users", response_model=UserOut, status_code=201)
async def create_user(
    req: CreateUserRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    existing = await db.execute(select(User).where(User.email == req.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already exists")

    user = User(
        tenant_id=current_user.tenant_id,
        email=req.email,
        full_name=req.full_name,
        hashed_password=hash_password(req.password),
        role=req.role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.patch("/admin/users/{user_id}", response_model=UserOut)
async def patch_user(
    user_id: uuid.UUID,
    req: PatchUserRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(
        select(User).where(User.id == user_id, User.tenant_id == current_user.tenant_id)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if req.role is not None:
        user.role = req.role
    if req.is_active is not None:
        user.is_active = req.is_active
    if req.full_name is not None:
        user.full_name = req.full_name

    await db.commit()
    await db.refresh(user)
    return user


@router.delete("/admin/users/{user_id}", status_code=204)
async def deactivate_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(
        select(User).where(User.id == user_id, User.tenant_id == current_user.tenant_id)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    await db.commit()


@router.get("/admin/stats", response_model=StatsResponse)
async def stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from datetime import datetime, timezone, timedelta
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    queries_today_r = await db.execute(
        select(func.count()).select_from(QueryLog).where(
            QueryLog.tenant_id == current_user.tenant_id,
            QueryLog.created_at >= today_start,
        )
    )
    queries_today = queries_today_r.scalar() or 0

    queries_total_r = await db.execute(
        select(func.count()).select_from(QueryLog).where(
            QueryLog.tenant_id == current_user.tenant_id
        )
    )
    queries_total = queries_total_r.scalar() or 0

    docs_r = await db.execute(
        select(func.count()).select_from(Document).where(
            Document.tenant_id == current_user.tenant_id
        )
    )
    docs_total = docs_r.scalar() or 0

    ingest_r = await db.execute(
        select(func.count()).select_from(IngestionRun).where(
            IngestionRun.tenant_id == current_user.tenant_id
        )
    )
    ingest_total = ingest_r.scalar() or 0

    # Rough cost estimate: cloud queries * $0.002 (gpt-4o-mini avg)
    cloud_r = await db.execute(
        select(func.count()).select_from(QueryLog).where(
            QueryLog.tenant_id == current_user.tenant_id,
            QueryLog.model_used == "cloud",
        )
    )
    cloud_count = cloud_r.scalar() or 0
    cost_estimate = round(cloud_count * 0.002, 4)

    return StatsResponse(
        queries_today=queries_today,
        queries_total=queries_total,
        documents_total=docs_total,
        ingestions_total=ingest_total,
        cost_estimate_usd=cost_estimate,
    )
