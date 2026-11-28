"""
VestiAI Background Try-On Worker Task (Celery + In-Process Async Fallback)
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import async_session_factory
from app.models.product import Product
from app.models.tryon import TryOnJob, TryOnResult, UsageRecord
from app.models.user import UserImage
from app.providers.factory import create_active_provider, is_remote_gpu_fallback_allowed
from app.providers.free_vton import FreeVTONProvider
from app.providers.remote_gpu import RemoteGPUProvider
from app.services.prompt_service import build_garment_description, build_prompt
from app.storage.r2 import storage
from app.workers.celery_app import celery_app

logger = logging.getLogger("vestiai.workers.tryon")


def utcnow():
    return datetime.now(timezone.utc)


async def process_tryon_async(job_id_str: str, garment_note: Optional[str] = None) -> None:
    """Async execution logic for try-on generation."""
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

            # 2. Load garment image bytes (from user upload or catalogue product)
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

            # 3. Build controlled server-side edit prompt & concise VTON garment descriptor
            parts = [part for part in (product_desc, garment_note) if part]
            combined_note = " ".join(parts) if parts else None
            prompt = build_prompt(job.category, combined_note)
            garment_desc = build_garment_description(
                job.category,
                product_name=product_name,
                product_description=product_desc,
                garment_note=garment_note,
            )

            # 4. Select AI provider (Connected External GPU -> Gemini -> Free Open VTON)
            provider = create_active_provider()

            # 5. Execute AI generation (fallback gracefully if temporary Colab tunnel disconnected)
            try:
                res = await provider.generate_tryon(
                    person_image=person_img_bytes,
                    garment_image=garment_img_bytes,
                    prompt=prompt,
                    resolution=job.resolution,
                    category=job.category,
                    garment_description=garment_desc,
                )
            except Exception as remote_exc:
                if isinstance(provider, RemoteGPUProvider) and is_remote_gpu_fallback_allowed():
                    logger.warning(
                        "External GPU unreachable (%s); falling back to FreeVTONProvider",
                        remote_exc,
                    )
                    res = await FreeVTONProvider().generate_tryon(
                        person_image=person_img_bytes,
                        garment_image=garment_img_bytes,
                        prompt=prompt,
                        resolution=job.resolution,
                        category=job.category,
                        garment_description=garment_desc,
                    )
                else:
                    raise

            # 6. Store generated image
            result_storage_key = f"vestiai/tryons/{job.user_id}/{job.id}/result.jpg"
            storage.upload_bytes(result_storage_key, res.image_data, content_type="image/jpeg")

            # 7. Record result & usage cost
            tryon_result = TryOnResult(
                job_id=job.id,
                result_storage_key=result_storage_key,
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
            logger.info("TryOn job %s completed via %s in %sms", job.id, res.provider_name, res.generation_time_ms)

        except Exception as exc:
            logger.exception("Failed processing try-on job %s: %s", job.id, exc)
            job.status = "failed"
            job.error_category = exc.__class__.__name__
            job.error_message = (str(exc).strip() or f"{exc.__class__.__name__} during AI generation")[:500]
            job.completed_at = utcnow()
            await session.commit()


@celery_app.task(name="tasks.process_tryon", bind=True, max_retries=0)
def process_tryon_task(self, job_id_str: str, garment_note: Optional[str] = None):
    """Celery task entry point (no blind retries to avoid double-billing)."""
    asyncio.run(process_tryon_async(job_id_str, garment_note=garment_note))
