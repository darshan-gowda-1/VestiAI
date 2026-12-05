"""
VestiAI API v1 - Admin, System Status, External Leffa GPU Connection & Local Storage Endpoints
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.product import Product
from app.models.tryon import TryOnJob, UsageRecord
from app.models.user import User
from app.providers.factory import (
    clear_runtime_remote_gpu,
    get_active_provider_metadata,
    get_effective_remote_gpu,
    get_remote_gpu_status_info,
    set_runtime_remote_gpu,
)
from app.providers.remote_gpu import probe_remote_gpu
from app.storage.r2 import storage

router = APIRouter(tags=["system"])


class RemoteGPUConnectRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=300)
    token: Optional[str] = Field("", max_length=200)


def _build_system_status_payload() -> dict:
    provider_name, model_name, is_free_tier = get_active_provider_metadata()
    remote_info = get_remote_gpu_status_info()
    provider_ready = bool(remote_info.get("remote_gpu_configured")) or settings.ALLOW_MOCK_PROVIDER or provider_name == "mock"
    return {
        "provider": provider_name,
        "provider_ready": provider_ready,
        "is_free_tier": is_free_tier,
        "allow_mock_provider": settings.ALLOW_MOCK_PROVIDER,
        "storage_mode": "r2" if storage.is_r2_configured else "local",
        "database_mode": "sqlite" if settings.is_sqlite else "postgresql",
        "model": model_name,
        **remote_info,
    }


@router.get("/system/status")
async def system_status():
    """Return non-sensitive AI provider, Leffa GPU worker, and infrastructure status."""
    return _build_system_status_payload()


@router.post("/system/remote-gpu")
async def connect_remote_gpu(
    payload: RemoteGPUConnectRequest,
    current_user: User = Depends(get_current_user),
):
    """Validate, probe (/health), and activate the franciszzj/Leffa GPU worker."""
    try:
        health_info = await probe_remote_gpu(payload.url, payload.token or "")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    set_runtime_remote_gpu(
        url=payload.url,
        token=payload.token or "",
        gpu_name=str(health_info.get("gpu_name") or "CUDA GPU"),
        model_name=str(health_info.get("model") or "franciszzj-leffa"),
        vram_gb=float(health_info.get("vram_gb") or 0.0),
        video_i2v_enabled=bool(health_info.get("video_i2v_enabled", False)),
    )
    return _build_system_status_payload()


@router.get("/system/remote-gpu/health")
async def ping_remote_gpu():
    """Pre-flight live availability check for the connected Kaggle/Colab Leffa worker."""
    cfg = get_effective_remote_gpu()
    if not cfg:
        return {"reachable": False, "detail": "No remote Leffa GPU configured."}
    try:
        health_info = await probe_remote_gpu(cfg.url, cfg.token)
        set_runtime_remote_gpu(
            url=cfg.url,
            token=cfg.token,
            gpu_name=str(health_info.get("gpu_name") or cfg.gpu_name),
            model_name=str(health_info.get("model") or cfg.model_name),
            vram_gb=float(health_info.get("vram_gb") or cfg.vram_gb),
            video_i2v_enabled=bool(health_info.get("video_i2v_enabled", False)),
        )
        return {
            "reachable": True,
            "gpu_name": health_info.get("gpu_name"),
            "vram_gb": health_info.get("vram_gb"),
            "video_i2v_enabled": bool(health_info.get("video_i2v_enabled", False)),
        }
    except Exception as exc:
        return {"reachable": False, "detail": str(exc)}


@router.delete("/system/remote-gpu")
async def disconnect_remote_gpu(
    current_user: User = Depends(get_current_user),
):
    """Disconnect the runtime external Leffa GPU worker."""
    clear_runtime_remote_gpu()
    return _build_system_status_payload()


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
    elif storage_key.endswith(".mp4"):
        media_type = "video/mp4"
    elif storage_key.endswith(".webm"):
        media_type = "video/webm"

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
