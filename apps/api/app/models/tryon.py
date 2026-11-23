"""
VestiAI Database Models - TryOnJob, TryOnResult, UsageRecord
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class TryOnJob(Base):
    __tablename__ = "tryon_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    person_image_id = Column(UUID(as_uuid=True), ForeignKey("user_images.id", ondelete="CASCADE"), nullable=False)
    garment_image_id = Column(UUID(as_uuid=True), ForeignKey("user_images.id", ondelete="SET NULL"), nullable=True)
    product_id = Column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    category = Column(String(50), nullable=False)  # tshirt, shirt, jacket, dress, trousers, skirt
    status = Column(String(20), default="queued", nullable=False, index=True)  # queued, processing, completed, failed, cancelled
    provider = Column(String(50), default="decart", nullable=False)
    model_name = Column(String(100), default="lucy-image-2", nullable=False)
    resolution = Column(String(10), default="720p", nullable=False)
    prompt_version = Column(String(20), default="1.0.0", nullable=False)
    error_category = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    queued_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="tryon_jobs")
    result = relationship("TryOnResult", back_populates="job", uselist=False, cascade="all, delete-orphan")
    usage_record = relationship("UsageRecord", back_populates="job", uselist=False, cascade="all, delete-orphan")


class TryOnResult(Base):
    __tablename__ = "tryon_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("tryon_jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    result_storage_key = Column(String(500), nullable=False)
    generation_time_ms = Column(Integer, nullable=True)
    provider_request_id = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    job = relationship("TryOnJob", back_populates="result")


class UsageRecord(Base):
    __tablename__ = "usage_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(UUID(as_uuid=True), ForeignKey("tryon_jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    model_cost = Column(Numeric(10, 4), nullable=False)
    currency = Column(String(3), default="USD", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    job = relationship("TryOnJob", back_populates="usage_record")
