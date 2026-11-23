"""
VestiAI Background Try-On Worker Task
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import async_session_factory
from app.models.product import Product
from app.models.tryon import TryOnJob, TryOnResult, UsageRecord
from app.models.user import UserImage
from app.providers.decart import DecartProvider
from app.providers.mock import MockProvider
from app.services.prompt_service import build_prompt
from app.storage.r2 import storage
from app.workers.celery_app import celery_app

logger = logging.getLogger("vestiai.workers.tryon")


def utcnow():
    return datetime.now(timezone.utc)


async def _process_tryon(job_id_str: str):
    """Async execution logic for try-on generation."""
    job_id = uuid.UUID(job_id_str)

    async with async_session_factory() as session:
        # 1. Fetch job and update status to processing
        stmt = select(TryOnJob).where(TryOnJob.id == job_id)
        job = (await session.execute(stmt)).scalar_one_or_none()
        if not job:
            logger.error("Try-on job %s not found in database", job_id)
            return

        job.status = "processing"
        job.started_at = utcnow()
        await session.commit()

        try:
            # 2. Fetch person image record
            stmt_p = select(UserImage).where(UserImage.id == job.person_image_id)
            person_img_rec = (await session.execute(stmt_p)).scalar_one_or_none()
            if not person_img_rec:
                raise ValueError("Person image record not found")

            # 3. Fetch garment image record or product
            garment_img_bytes = b""
            product_desc = None
            if job.garment_image_id:
                stmt_g = select(UserImage).where(UserImage.id == job.garment_image_id)
                garment_rec = (await session.execute(stmt_g)).scalar_one_or_none()
                if garment_rec and storage.is_configured:
                    garment_img_bytes = storage.download_bytes(garment_rec.storage_key)
            elif job.product_id:
                stmt_prod = select(Product).options(selectinload(Product.images)).where(Product.id == job.product_id)
                prod = (await session.execute(stmt_prod)).scalar_one_or_none()
                if prod:
                    product_desc = prod.description
                    if prod.images and storage.is_configured:
                        garment_img_bytes = storage.download_bytes(prod.images[0].storage_key)

            # Download person image bytes
            person_img_bytes = b""
            if storage.is_configured:
                person_img_bytes = storage.download_bytes(person_img_rec.storage_key)
            else:
                # In development without R2, provide placeholder dummy bytes
                person_img_bytes = b"\xff\xd8\xff" + b"\x00" * 2000

            if not garment_img_bytes:
                garment_img_bytes = b"\xff\xd8\xff" + b"\x00" * 2000

            # 4. Construct prompt
            prompt = build_prompt(job.category, product_desc)

            # 5. Select provider
            if settings.DECART_API_KEY:
                provider = DecartProvider()
            else:
                logger.warning("No DECART_API_KEY found, using MockProvider for development")
                provider = MockProvider()

            # 6. Execute AI generation
            res = await provider.generate_tryon(
                person_image=person_img_bytes,
                garment_image=garment_img_bytes,
                prompt=prompt,
                resolution=job.resolution,
            )

            # 7. Upload result to R2
            result_storage_key = f"vestiai/tryons/{job.user_id}/{job.id}/result.jpg"
            if storage.is_configured:
                storage.upload_bytes(result_storage_key, res.image_data, content_type="image/jpeg")

            # 8. Store result and usage record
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

            # 9. Mark job completed
            job.status = "completed"
            job.completed_at = utcnow()
            job.provider = res.provider_name
            job.model_name = res.model_name
            await session.commit()
            logger.info("TryOn job %s completed successfully", job.id)

        except Exception as exc:
            logger.exception("Failed processing try-on job %s: %s", job.id, exc)
            job.status = "failed"
            job.error_category = exc.__class__.__name__
            job.error_message = str(exc)[:500]
            job.completed_at = utcnow()
            await session.commit()


@celery_app.task(name="tasks.process_tryon", bind=True, max_retries=2)
def process_tryon_task(self, job_id_str: str):
    """Celery task entry point."""
    try:
        asyncio.run(_process_tryon(job_id_str))
    except Exception as exc:
        logger.error("Celery task execution failed: %s", exc)
        raise self.retry(exc=exc, countdown=10)
