"""
VestiAI AI Provider - Decart Lucy Image 2 (Optional Paid Provider)
"""
import time
import logging
from typing import Optional

import httpx

from app.core.config import settings
from app.providers.base import VirtualTryOnProvider, TryOnResult
from app.providers.image_utils import normalize_to_jpeg, validate_and_format_output

logger = logging.getLogger("vestiai.providers.decart")

DECART_PRICING = {
    "480p": 0.01,
    "720p": 0.02,
}


class DecartProvider(VirtualTryOnProvider):
    """Decart Lucy Image 2 virtual try-on provider."""

    def __init__(self, api_key: Optional[str] = None, api_url: Optional[str] = None):
        self.api_key = api_key if api_key is not None else settings.DECART_API_KEY
        self.api_url = api_url or settings.DECART_API_URL
        if not self.api_key or self.api_key == "replace_me":
            raise ValueError("DECART_API_KEY is not configured")

    async def generate_tryon(
        self,
        person_image: bytes,
        garment_image: bytes,
        prompt: str,
        resolution: str = "720p",
        category: str = "jacket",
        garment_description: Optional[str] = None,
    ) -> TryOnResult:
        if resolution not in DECART_PRICING:
            raise ValueError(f"Unsupported resolution: {resolution}. Use 480p or 720p.")

        person_jpeg = normalize_to_jpeg(person_image)
        garment_jpeg = normalize_to_jpeg(garment_image)

        headers = {"X-API-KEY": self.api_key}
        files = {
            "data": ("person.jpg", person_jpeg, "image/jpeg"),
            "reference_image": ("garment.jpg", garment_jpeg, "image/jpeg"),
        }
        form_data = {
            "prompt": prompt,
            "resolution": resolution,
        }

        start_time = time.monotonic()

        async with httpx.AsyncClient(timeout=120.0) as client:
            logger.info(
                "Sending try-on request to Decart (category=%s, resolution=%s, prompt_length=%d)",
                category,
                resolution,
                len(prompt),
            )
            response = await client.post(
                self.api_url,
                headers=headers,
                files=files,
                data=form_data,
            )

        elapsed_ms = int((time.monotonic() - start_time) * 1000)

        if response.status_code != 200:
            logger.error(
                "Decart API error: status=%d, body=%s",
                response.status_code,
                response.text[:300],
            )
            raise RuntimeError(
                f"Decart API error ({response.status_code}): {response.text[:200]}"
            )

        image_data = validate_and_format_output(response.content, provider_label="Decart API")
        logger.info("Decart generation complete: %d bytes in %dms", len(image_data), elapsed_ms)

        return TryOnResult(
            image_data=image_data,
            provider_name=self.get_provider_name(),
            model_name=settings.DECART_IMAGE_MODEL,
            resolution=resolution,
            generation_time_ms=elapsed_ms,
            cost_usd=self.get_cost_per_generation(resolution),
            provider_request_id=response.headers.get("x-request-id"),
        )

    def get_provider_name(self) -> str:
        return "decart"

    def get_cost_per_generation(self, resolution: str) -> float:
        return DECART_PRICING.get(resolution, 0.02)
