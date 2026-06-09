from __future__ import annotations

import uuid
from sqlalchemy import Column, String, DateTime, ForeignKey, func, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from .base import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    source = Column(String(50), nullable=False)       # email | news | twitter
    ticker = Column(String(20), nullable=True)
    category = Column(String(100), nullable=True)
    title = Column(String(500), nullable=False, default="")
    body_preview = Column(Text, nullable=True)         # first 300 chars
    source_id = Column(String(255), nullable=True, index=True)  # for dedup
    chroma_id = Column(String(255), nullable=True)
    ingested_at = Column(DateTime(timezone=True), server_default=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    tenant = relationship("Tenant", back_populates="documents")
