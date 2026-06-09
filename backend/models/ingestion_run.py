from __future__ import annotations

import uuid
from sqlalchemy import Column, String, DateTime, ForeignKey, func, Integer, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from .base import Base


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    source_type = Column(String(50), nullable=False)   # email | news
    status = Column(String(20), nullable=False, default="running")  # running | success | failed
    items_ingested = Column(Integer, nullable=False, default=0)
    error_msg = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    finished_at = Column(DateTime(timezone=True), nullable=True)

    tenant = relationship("Tenant", back_populates="ingestion_runs")
