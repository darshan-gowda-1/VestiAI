"""
VestiAI API v1 - Virtual Try-On Endpoints
"""
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models.tryon import TryOnJob
from app.models.user import User, UserImage
from app.schemas.all import TryOnCreateRequest, TryOnJobResponse
from app.services.prompt_service import build_prompt

router = APIRouter(prefix="/tryons", tags=["tryons"])


@router.post("", response_model=TryOnJobResponse, status_code=status.HTTP_201_CREATED)
async def create_tryon_job(
    payload: TryOnCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new virtual try-on job and enqueue for background generation.
    """
    # 1. Verify person image exists and belongs to current user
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

    # 2. Verify garment image if provided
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

    # 3. Create TryOnJob record
    job = TryOnJob(
        user_id=current_user.id,
        person_image_id=payload.person_image_id,
        garment_image_id=payload.garment_image_id,
        product_id=payload.product_id,
        category=payload.category,
        resolution=payload.resolution,
        status="queued",
        provider="decart",
        model_name="lucy-image-2",
        prompt_version="1.0.0",
    )
    db.add(job)
    await db.flush()
    await db.refresh(job)

    # Note: Worker task enqueue will be hooked here (Celery task.delay(str(job.id)))

    return job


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

    return job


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
    result = await db.execute(stmt)
    return result.scalars().all()


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tryon(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a try-on record and its associated result."""
    stmt = select(TryOnJob).where(TryOnJob.id == job_id, TryOnJob.user_id == current_user.id)
    job = (await db.execute(stmt)).scalar_one_or_none()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Try-on job not found",
        )

    await db.delete(job)
    return None
