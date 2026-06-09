from __future__ import annotations

import uuid
from sqlalchemy import Column, String, Boolean, JSON, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from .base import Base


class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, nullable=False)
    plan = Column(String(20), nullable=False, default="free")  # free | pro
    is_active = Column(Boolean, nullable=False, default=True)
    settings_json = Column(JSON, nullable=False, default=dict)
    # e.g. {"tickers": ["AAPL"], "categories": {...}, "email_connector": "imap"}
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    users = relationship("User", back_populates="tenant", lazy="select")
    documents = relationship("Document", back_populates="tenant", lazy="select")
    query_logs = relationship("QueryLog", back_populates="tenant", lazy="select")
    ingestion_runs = relationship("IngestionRun", back_populates="tenant", lazy="select")
