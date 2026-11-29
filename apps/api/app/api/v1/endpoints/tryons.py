"""
VestiAI API v1 - Virtual Try-On Endpoints
"""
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
from app.providers.factory import get_active_provider_metadata
from app.schemas.all import TryOnCreateRequest, TryOnJobResponse, TryOnResultResponse
from app.services.prompt_service import PROMPT_VERSION
from app.storage.r2 import storage
from app.workers.tryon_worker import process_tryon_async, process_tryon_task

router = APIRouter(prefix="/tryons", tags=["tryons"])


async def _serialize_job(job: TryOnJob, db: AsyncSession) -> TryOnJobResponse:
    """Attach accessible URLs for person, garment, and generated result."""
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
        result_resp = TryOnResultResponse(
            id=job.result.id,
            result_storage_key=job.result.result_storage_key,
            result_url=storage.get_access_url(job.result.result_storage_key),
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
            {
                "mask_image_id": mask_id_str,
                "leffa_model_type": payload.leffa_model_type,
                "ref_acceleration": payload.ref_acceleration,
                "repaint": payload.repaint,
                "preprocess_garment": payload.preprocess_garment,
                "steps": payload.steps,
                "scale": payload.scale,
                "seed": payload.seed,
            },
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
    """Delete a try-on record and its associated result."""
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
        storage.delete_object(job.result.result_storage_key)

    await db.delete(job)
    return None
