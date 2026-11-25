"""
VestiAI AI Provider - Decart Lucy Image 2
"""
import time
import logging
from io import BytesIO
from typing import Optional

import httpx
from PIL import Image, ImageOps

from app.core.config import settings
from app.providers.base import VirtualTryOnProvider, TryOnResult

logger = logging.getLogger("vestiai.providers.decart")

DECART_PRICING = {
    "480p": 0.01,
    "720p": 0.02,
}


def _normalize_to_jpeg(raw_bytes: bytes) -> bytes:
    """Normalize input image (PNG/WebP/EXIF-rotated JPEG) into clean RGB JPEG bytes."""
    img = Image.open(BytesIO(raw_bytes))
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "P", "LA"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "P":
            img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1] if "A" in img.mode else None)
        img = background
    elif img.mode != "RGB":
        img = img.convert("RGB")

    # Constrain max dimension to 2048px for optimal API latency
    img.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def _validate_output_image(data: bytes) -> bytes:
    """Verify provider response bytes decode as a real image."""
    if not data or len(data) < 1000:
        raise RuntimeError("Decart API returned an empty or truncated response")
    try:
        img = Image.open(BytesIO(data))
        img.verify()
        return data
    except Exception as exc:
        raise RuntimeError(f"Decart API response is not a valid image: {exc}") from exc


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
    ) -> TryOnResult:
        if resolution not in DECART_PRICING:
            raise ValueError(f"Unsupported resolution: {resolution}. Use 480p or 720p.")

        person_jpeg = _normalize_to_jpeg(person_image)
        garment_jpeg = _normalize_to_jpeg(garment_image)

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
                "Sending try-on request to Decart (resolution=%s, prompt_length=%d)",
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

        image_data = _validate_output_image(response.content)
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
