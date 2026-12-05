"""
VestiAI Database Models - TryOnJob, TryOnResult, UsageRecord
"""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TryOnJob(Base):
    __tablename__ = "tryon_jobs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    person_image_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("user_images.id", ondelete="CASCADE"), nullable=False)
    garment_image_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("user_images.id", ondelete="SET NULL"), nullable=True)
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(50), default="leffa_remote", nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), default="franciszzj-leffa", nullable=False)
    resolution: Mapped[str] = mapped_column(String(10), default="720p", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(20), default="1.0.0", nullable=False)
    converted_to_cart: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="tryon_jobs")
    result: Mapped[Optional["TryOnResult"]] = relationship("TryOnResult", back_populates="job", uselist=False, cascade="all, delete-orphan")
    usage_record: Mapped[Optional["UsageRecord"]] = relationship("UsageRecord", back_populates="job", uselist=False, cascade="all, delete-orphan")


class TryOnResult(Base):
    __tablename__ = "tryon_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("tryon_jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    result_storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    densepose_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    mask_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    video_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    video_provider: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    video_status: Mapped[str] = mapped_column(String(24), default="none", nullable=False)
    video_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    video_generation_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    background_ssim: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    background_psnr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    leffa_model_variant: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    inference_breakdown_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    generation_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    provider_request_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    job: Mapped["TryOnJob"] = relationship("TryOnJob", back_populates="result")


class UsageRecord(Base):
    __tablename__ = "usage_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("tryon_jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    model_cost: Mapped[Decimal | float] = mapped_column(Numeric(10, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    job: Mapped["TryOnJob"] = relationship("TryOnJob", back_populates="usage_record")
