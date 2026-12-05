"""
VestiAI API v1 - Virtual Try-On & Image-to-Video Animation Endpoints
"""
import json
import uuid
from typing import List
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.endpoints.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.product import Product
from app.models.tryon import TryOnJob
from app.models.user import User, UserImage
from app.providers.factory import create_active_provider, get_active_provider_metadata
from app.providers.remote_gpu import RemoteGPUProvider
from app.schemas.all import (
    TryOnAnimateRequest,
    TryOnCreateRequest,
    TryOnJobResponse,
    TryOnResultResponse,
)
from app.services.prompt_service import PROMPT_VERSION
from app.storage.r2 import storage
from app.workers.tryon_worker import process_tryon_async, process_tryon_task

router = APIRouter(prefix="/tryons", tags=["tryons"])


async def _serialize_job(job: TryOnJob, db: AsyncSession) -> TryOnJobResponse:
    """Attach accessible URLs for person, garment, explainability maps, and video."""
    person_url = None
    garment_url = None

    p_stmt = select(UserImage).where(UserImage.id == job.person_image_id)
    p_img = (await db.execute(p_stmt)).scalar_one_or_none()
    if p_img:
        person_url = storage.get_access_url(p_img.storage_key)

    if job.garment_image_id:
        g_stmt = select(UserImage).where(UserImage.id == job.garment_image_id)
        g_img = (await db.execute(g_stmt)).scalar_one_or_none()
        if g_img:
            garment_url = storage.get_access_url(g_img.storage_key)
    elif job.product_id:
        prod_stmt = (
            select(Product)
            .options(selectinload(Product.images))
            .where(Product.id == job.product_id)
        )
        prod = (await db.execute(prod_stmt)).scalar_one_or_none()
        if prod and prod.images:
            garment_url = storage.get_access_url(prod.images[0].storage_key)

    result_resp = None
    if job.result:
        breakdown_dict: dict[str, float] | None = None
        if job.result.inference_breakdown_json:
            try:
                parsed_bd = json.loads(job.result.inference_breakdown_json)
                if isinstance(parsed_bd, dict):
                    breakdown_dict = {str(k): float(v) for k, v in parsed_bd.items()}
            except ValueError:
                breakdown_dict = None

        result_resp = TryOnResultResponse(
            id=job.result.id,
            result_storage_key=job.result.result_storage_key,
            result_url=storage.get_access_url(job.result.result_storage_key),
            densepose_url=(
                storage.get_access_url(job.result.densepose_storage_key)
                if job.result.densepose_storage_key
                else None
            ),
            mask_url=(
                storage.get_access_url(job.result.mask_storage_key)
                if job.result.mask_storage_key
                else None
            ),
            video_url=(
                storage.get_access_url(job.result.video_storage_key)
                if job.result.video_storage_key
                else None
            ),
            video_provider=job.result.video_provider,
            video_status=getattr(job.result, "video_status", "none") or "none",
            video_error=getattr(job.result, "video_error", None),
            video_generation_time_ms=job.result.video_generation_time_ms,
            background_ssim=job.result.background_ssim,
            background_psnr=job.result.background_psnr,
            leffa_model_variant=job.result.leffa_model_variant,
            inference_breakdown=breakdown_dict,
            generation_time_ms=job.result.generation_time_ms,
            created_at=job.result.created_at,
        )

    return TryOnJobResponse(
        id=job.id,
        user_id=job.user_id,
        person_image_id=job.person_image_id,
        garment_image_id=job.garment_image_id,
        product_id=job.product_id,
        category=job.category,
        status=job.status,
        provider=job.provider,
        model_name=job.model_name,
        resolution=job.resolution,
        converted_to_cart=bool(job.converted_to_cart),
        queued_at=job.queued_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        error_message=job.error_message,
        person_url=person_url,
        garment_url=garment_url,
        result=result_resp,
    )


@router.post("", response_model=TryOnJobResponse, status_code=status.HTTP_201_CREATED)
async def create_tryon_job(
    payload: TryOnCreateRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a virtual try-on job and dispatch background AI generation."""
    stmt = select(UserImage).where(
        UserImage.id == payload.person_image_id,
        UserImage.user_id == current_user.id,
        UserImage.image_type == "person",
    )
    person_img = (await db.execute(stmt)).scalar_one_or_none()
    if not person_img:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Person image not found or not owned by user",
        )

    if not payload.garment_image_id and not payload.product_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either garment_image_id or product_id is required",
        )

    if payload.garment_image_id:
        stmt_g = select(UserImage).where(
            UserImage.id == payload.garment_image_id,
            UserImage.user_id == current_user.id,
        )
        garment_img = (await db.execute(stmt_g)).scalar_one_or_none()
        if not garment_img:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Garment image not found",
            )

    if payload.mask_image_id:
        stmt_m = select(UserImage).where(
            UserImage.id == payload.mask_image_id,
            UserImage.user_id == current_user.id,
        )
        mask_img = (await db.execute(stmt_m)).scalar_one_or_none()
        if not mask_img:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Mask image not found",
            )

    if payload.product_id:
        stmt_p = select(Product).where(Product.id == payload.product_id)
        prod = (await db.execute(stmt_p)).scalar_one_or_none()
        if not prod:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Catalogue product not found",
            )

    try:
        active_provider, active_model, _ = get_active_provider_metadata()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    job = TryOnJob(
        user_id=current_user.id,
        person_image_id=payload.person_image_id,
        garment_image_id=payload.garment_image_id,
        product_id=payload.product_id,
        category=payload.category,
        resolution=payload.resolution,
        status="queued",
        provider=active_provider,
        model_name=active_model,
        prompt_version=PROMPT_VERSION,
    )
    db.add(job)
    await db.commit()

    stmt_refresh = (
        select(TryOnJob)
        .options(selectinload(TryOnJob.result))
        .where(TryOnJob.id == job.id)
    )
    job = (await db.execute(stmt_refresh)).scalar_one()

    mask_id_str = str(payload.mask_image_id) if payload.mask_image_id else None
    if settings.CELERY_ENABLED:
        process_tryon_task.delay(
            str(job.id),
            payload.garment_note,
            mask_id_str,
            payload.leffa_model_type,
            payload.ref_acceleration,
            payload.repaint,
            payload.preprocess_garment,
            payload.steps,
            payload.scale,
            payload.seed,
        )
    else:
        background_tasks.add_task(
            process_tryon_async,
            str(job.id),
            payload.garment_note,
            mask_id_str,
            payload.leffa_model_type,
            payload.ref_acceleration,
            payload.repaint,
            payload.preprocess_garment,
            payload.steps,
            payload.scale,
            payload.seed,
        )

    return await _serialize_job(job, db)


@router.post("/{job_id}/animate")
async def animate_tryon_result(
    job_id: uuid.UUID,
    payload: TryOnAnimateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Upgrade a completed still try-on result into a live runway video clip.
    Attempts external GPU SVD-XT FP16 /animate synthesis first; if unavailable,
    cleanly returns fallback_mode='browser_3d_motion' so the client WebGL motion player runs seamlessly.
    """
    stmt = (
        select(TryOnJob)
        .options(selectinload(TryOnJob.result))
        .where(TryOnJob.id == job_id, TryOnJob.user_id == current_user.id)
    )
    job = (await db.execute(stmt)).scalar_one_or_none()
    if not job or not job.result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Completed try-on result not found")

    if job.result.video_storage_key:
        return {
            "mode": "gpu_video",
            "video_status": "completed",
            "video_url": storage.get_access_url(job.result.video_storage_key),
            "video_provider": job.result.video_provider or "svd-xt-fp16",
            "generation_time_ms": job.result.video_generation_time_ms,
        }

    result_bytes = storage.download_bytes(job.result.result_storage_key)

    try:
        provider = create_active_provider()
    except ValueError:
        job.result.video_status = "browser_fallback"
        await db.commit()
        return {
            "mode": "browser_3d_motion",
            "video_status": "browser_fallback",
            "motion_style": payload.motion_style,
            "detail": "External GPU not connected; using interactive client-side 3D motion preview.",
        }

    if isinstance(provider, RemoteGPUProvider):
        animated = await provider.animate_image(
            image_bytes=result_bytes,
            motion_style=payload.motion_style,
            num_frames=payload.num_frames,
            fps=payload.fps,
            motion_bucket_id=payload.motion_bucket_id,
        )
        if animated is not None:
            video_bytes, video_model, elapsed_ms = animated
            video_key = f"vestiai/tryons/{job.user_id}/{job.id}/runway.mp4"
            storage.upload_bytes(video_key, video_bytes, content_type="video/mp4")
            job.result.video_storage_key = video_key
            job.result.video_provider = video_model
            job.result.video_status = "completed"
            job.result.video_error = None
            job.result.video_generation_time_ms = elapsed_ms
            await db.commit()
            return {
                "mode": "gpu_video",
                "video_status": "completed",
                "video_url": storage.get_access_url(video_key),
                "video_provider": video_model,
                "generation_time_ms": elapsed_ms,
            }

    job.result.video_status = "browser_fallback"
    await db.commit()
    return {
        "mode": "browser_3d_motion",
        "video_status": "browser_fallback",
        "motion_style": payload.motion_style,
        "detail": "SVD-XT GPU video checkpoint inactive; running browser canvas motion preview (client-side transition only).",
    }


@router.post("/{job_id}/cancel", response_model=TryOnJobResponse)
async def cancel_tryon_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Cancel an in-flight or queued try-on job cleanly."""
    stmt = (
        select(TryOnJob)
        .options(selectinload(TryOnJob.result))
        .where(TryOnJob.id == job_id, TryOnJob.user_id == current_user.id)
    )
    job = (await db.execute(stmt)).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Try-on job not found")
    if job.status in ("queued", "processing"):
        job.status = "cancelled"
        job.error_message = "Cancelled by user."
        await db.commit()
    return await _serialize_job(job, db)


@router.get("/{job_id}", response_model=TryOnJobResponse)
async def get_tryon_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the status and result of a virtual try-on job."""
    stmt = (
        select(TryOnJob)
        .options(selectinload(TryOnJob.result))
        .where(TryOnJob.id == job_id, TryOnJob.user_id == current_user.id)
    )
    job = (await db.execute(stmt)).scalar_one_or_none()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Try-on job not found",
        )

    return await _serialize_job(job, db)


@router.get("", response_model=List[TryOnJobResponse])
async def list_user_tryons(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List the current user's virtual try-on history."""
    stmt = (
        select(TryOnJob)
        .options(selectinload(TryOnJob.result))
        .where(TryOnJob.user_id == current_user.id)
        .order_by(TryOnJob.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    jobs = (await db.execute(stmt)).scalars().all()
    return [await _serialize_job(j, db) for j in jobs]


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tryon(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a try-on record and all associated images/videos."""
    stmt = (
        select(TryOnJob)
        .options(selectinload(TryOnJob.result))
        .where(TryOnJob.id == job_id, TryOnJob.user_id == current_user.id)
    )
    job = (await db.execute(stmt)).scalar_one_or_none()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Try-on job not found",
        )

    if job.result:
        for key in (
            job.result.result_storage_key,
            job.result.densepose_storage_key,
            job.result.mask_storage_key,
            job.result.video_storage_key,
        ):
            if key:
                storage.delete_object(key)

    await db.delete(job)
    return None
