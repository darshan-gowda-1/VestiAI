"""
VestiAI API v1 - Admin, System Status & Local Storage Endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.product import Product
from app.models.tryon import TryOnJob, UsageRecord
from app.models.user import User
from app.providers.factory import get_active_provider_metadata
from app.storage.r2 import storage

router = APIRouter(tags=["system"])


@router.get("/system/status")
async def system_status():
    """Return non-sensitive AI provider and infrastructure status."""
    provider_name, model_name, is_free_tier = get_active_provider_metadata()
    return {
        "provider": provider_name,
        "provider_ready": True,
        "is_free_tier": is_free_tier,
        "hf_token_configured": settings.hf_token_configured,
        "gemini_configured": settings.gemini_configured,
        "decart_configured": settings.decart_configured,
        "allow_mock_provider": settings.ALLOW_MOCK_PROVIDER,
        "storage_mode": "r2" if storage.is_r2_configured else "local",
        "database_mode": "sqlite" if settings.is_sqlite else "postgresql",
        "model": model_name,
    }


@router.get("/storage/{storage_key:path}")
async def serve_local_storage(storage_key: str):
    """Serve locally stored images in development when R2 is not configured."""
    if storage.is_r2_configured:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Direct storage route disabled when R2 is active",
        )
    try:
        data = storage.download_bytes(storage_key)
    except (ValueError, FileNotFoundError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")

    media_type = "image/jpeg"
    if storage_key.endswith(".png"):
        media_type = "image/png"
    elif storage_key.endswith(".webp"):
        media_type = "image/webp"

    return Response(content=data, media_type=media_type)


@router.get("/admin/analytics")
async def get_admin_analytics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve usage, job, and cost analytics (admin only)."""
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")

    total_users = (await db.execute(select(func.count(User.id)))).scalar() or 0
    total_products = (await db.execute(select(func.count(Product.id)))).scalar() or 0
    total_jobs = (await db.execute(select(func.count(TryOnJob.id)))).scalar() or 0
    completed_jobs = (
        await db.execute(select(func.count(TryOnJob.id)).where(TryOnJob.status == "completed"))
    ).scalar() or 0
    failed_jobs = (
        await db.execute(select(func.count(TryOnJob.id)).where(TryOnJob.status == "failed"))
    ).scalar() or 0
    total_cost = (await db.execute(select(func.sum(UsageRecord.model_cost)))).scalar() or 0.0

    return {
        "total_users": total_users,
        "total_products": total_products,
        "total_jobs": total_jobs,
        "completed_jobs": completed_jobs,
        "failed_jobs": failed_jobs,
        "total_cost_usd": float(total_cost),
    }
