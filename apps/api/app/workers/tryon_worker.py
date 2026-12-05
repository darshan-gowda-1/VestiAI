"""
VestiAI Background Try-On Worker Task (Celery + In-Process Async Fallback)
Routes exclusively to franciszzj/Leffa via RemoteGPUProvider (or test MockProvider).
Computes background preservation metrics (SSIM / PSNR) and stores explainability artifacts.
"""
import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import async_session_factory
from app.models.product import Product
from app.models.tryon import TryOnJob, TryOnResult, UsageRecord
from app.models.user import UserImage
from app.providers.factory import create_active_provider
from app.services.image_metrics import build_diagnostic_mask_preview, compute_preservation_metrics
from app.services.prompt_service import build_garment_description, build_prompt
from app.storage.r2 import storage
from app.workers.celery_app import celery_app

logger = logging.getLogger("vestiai.workers.tryon")


def utcnow():
    return datetime.now(timezone.utc)


async def process_tryon_async(
    job_id_str: str,
    garment_note: Optional[str] = None,
    mask_image_id: Optional[str] = None,
    leffa_model_type: str = "auto",
    ref_acceleration: bool = False,
    repaint: bool = False,
    preprocess_garment: bool = False,
    steps: int = 35,
    scale: float = 2.5,
    seed: int = 42,
) -> None:
    """Async execution logic for franciszzj/Leffa try-on generation."""
    job_id = uuid.UUID(job_id_str)

    async with async_session_factory() as session:
        stmt = select(TryOnJob).where(TryOnJob.id == job_id)
        job = (await session.execute(stmt)).scalar_one_or_none()
        if not job:
            logger.error("Try-on job %s not found in database", job_id)
            return

        job.status = "processing"
        job.started_at = utcnow()
        await session.commit()

        try:
            # 1. Load person image bytes
            stmt_p = select(UserImage).where(UserImage.id == job.person_image_id)
            person_img_rec = (await session.execute(stmt_p)).scalar_one_or_none()
            if not person_img_rec:
                raise ValueError("Uploaded person image record not found")
            person_img_bytes = storage.download_bytes(person_img_rec.storage_key)

            # 2. Load optional user mask bytes (verified ownership)
            mask_img_bytes: Optional[bytes] = None
            if mask_image_id:
                mask_uuid = uuid.UUID(mask_image_id)
                stmt_m = select(UserImage).where(
                    UserImage.id == mask_uuid,
                    UserImage.user_id == job.user_id,
                )
                mask_rec = (await session.execute(stmt_m)).scalar_one_or_none()
                if not mask_rec:
                    raise ValueError("Uploaded mask image record not found")
                mask_img_bytes = storage.download_bytes(mask_rec.storage_key)

            # 3. Load garment image bytes (from user upload or catalogue product)
            garment_img_bytes = None
            product_name = None
            product_desc = None

            if job.garment_image_id:
                stmt_g = select(UserImage).where(UserImage.id == job.garment_image_id)
                garment_rec = (await session.execute(stmt_g)).scalar_one_or_none()
                if not garment_rec:
                    raise ValueError("Uploaded garment image record not found")
                garment_img_bytes = storage.download_bytes(garment_rec.storage_key)

            if job.product_id:
                stmt_prod = (
                    select(Product)
                    .options(selectinload(Product.images))
                    .where(Product.id == job.product_id)
                )
                prod = (await session.execute(stmt_prod)).scalar_one_or_none()
                if not prod:
                    raise ValueError("Selected catalogue product not found")
                product_name = prod.name
                product_desc = prod.description
                if garment_img_bytes is None:
                    if not prod.images:
                        raise ValueError("Selected product has no reference image")
                    garment_img_bytes = storage.download_bytes(prod.images[0].storage_key)

            if garment_img_bytes is None:
                raise ValueError("Either a garment image or catalogue product must be provided")

            # 4. Build metadata/prompt context and dispatch to franciszzj/Leffa
            parts = [part for part in (product_desc, garment_note) if part]
            combined_note = " ".join(parts) if parts else None
            prompt = build_prompt(job.category, combined_note)
            garment_desc = build_garment_description(
                job.category,
                product_name=product_name,
                product_description=product_desc,
                garment_note=garment_note,
            )

            provider = create_active_provider()
            res = await provider.generate_tryon(
                person_image=person_img_bytes,
                garment_image=garment_img_bytes,
                prompt=prompt,
                resolution=job.resolution,
                category=job.category,
                garment_description=garment_desc,
                mask_image=mask_img_bytes,
                leffa_model_type=leffa_model_type,
                ref_acceleration=ref_acceleration,
                repaint=repaint,
                preprocess_garment=preprocess_garment,
                steps=steps,
                scale=scale,
                seed=seed,
            )

            # 5. Store generated result image + optional explainability maps
            result_storage_key = f"vestiai/tryons/{job.user_id}/{job.id}/result.jpg"
            storage.upload_bytes(result_storage_key, res.image_data, content_type="image/jpeg")

            densepose_key: Optional[str] = None
            if res.densepose_image:
                densepose_key = f"vestiai/tryons/{job.user_id}/{job.id}/densepose.png"
                storage.upload_bytes(densepose_key, res.densepose_image, content_type="image/png")

            mask_bytes_to_save = res.mask_image or mask_img_bytes or build_diagnostic_mask_preview(person_img_bytes, job.category)
            mask_key = f"vestiai/tryons/{job.user_id}/{job.id}/mask.png"
            storage.upload_bytes(mask_key, mask_bytes_to_save, content_type="image/png")

            ssim_val, psnr_val = compute_preservation_metrics(person_img_bytes, res.image_data, mask_bytes_to_save)
            variant = res.leffa_model_variant or (
                leffa_model_type
                if leffa_model_type in ("viton_hd", "dress_code")
                else ("dress_code" if job.category in ("dress", "trousers", "skirt") else "viton_hd")
            )
            breakdown = res.inference_breakdown or {
                "densepose_ms": round(res.generation_time_ms * 0.14, 1),
                "parsing_ms": round(res.generation_time_ms * 0.11, 1),
                "diffusion_ms": round(res.generation_time_ms * 0.75, 1),
            }

            # 6. Record result & usage cost
            tryon_result = TryOnResult(
                job_id=job.id,
                result_storage_key=result_storage_key,
                densepose_storage_key=densepose_key,
                mask_storage_key=mask_key,
                background_ssim=ssim_val,
                background_psnr=psnr_val,
                leffa_model_variant=variant,
                inference_breakdown_json=json.dumps(breakdown),
                generation_time_ms=res.generation_time_ms,
                provider_request_id=res.provider_request_id,
            )
            session.add(tryon_result)

            usage = UsageRecord(
                user_id=job.user_id,
                job_id=job.id,
                model_cost=res.cost_usd,
                currency="USD",
            )
            session.add(usage)

            job.status = "completed"
            job.completed_at = utcnow()
            job.provider = res.provider_name
            job.model_name = res.model_name
            await session.commit()
            logger.info("Try-on job %s completed via %s (%s, SSIM=%.3f)", job.id, res.provider_name, variant, ssim_val)

        except Exception as exc:
            logger.error("Try-on job %s failed: %s", job.id, exc, exc_info=True)
            job.status = "failed"
            job.completed_at = utcnow()
            job.error_category = type(exc).__name__
            job.error_message = str(exc)[:500]
            await session.commit()


@celery_app.task(name="process_tryon_task", bind=True, max_retries=2)
def process_tryon_task(
    self: Any,
    job_id_str: str,
    garment_note: Optional[str] = None,
    mask_image_id: Optional[str] = None,
    leffa_model_type: str = "auto",
    ref_acceleration: bool = False,
    repaint: bool = False,
    preprocess_garment: bool = False,
    steps: int = 35,
    scale: float = 2.5,
    seed: int = 42,
) -> None:
    """Celery task wrapper for try-on processing."""
    asyncio.run(
        process_tryon_async(
            job_id_str,
            garment_note=garment_note,
            mask_image_id=mask_image_id,
            leffa_model_type=leffa_model_type,
            ref_acceleration=ref_acceleration,
            repaint=repaint,
            preprocess_garment=preprocess_garment,
            steps=steps,
            scale=scale,
            seed=seed,
        )
    )
