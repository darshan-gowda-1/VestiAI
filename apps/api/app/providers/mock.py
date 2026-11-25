"""
VestiAI AI Provider - Mock (Development & Testing ONLY)
"""
import time
import logging
from io import BytesIO
from typing import Optional

from PIL import Image

from app.providers.base import VirtualTryOnProvider, TryOnResult


logger = logging.getLogger("vestiai.providers.mock")


class MockProvider(VirtualTryOnProvider):
    """
    Mock virtual try-on provider for development and automated testing.

    WARNING: This provider generates a placeholder image. It MUST NOT be used
    in production. The job status should clearly indicate this is a mock result.
    """

    async def generate_tryon(
        self,
        person_image: bytes,
        garment_image: bytes,
        prompt: str,
        resolution: str = "720p",
        category: str = "jacket",
        garment_description: Optional[str] = None,
    ) -> TryOnResult:
        logger.warning("MockProvider is generating a placeholder — NOT for production use")

        start_time = time.monotonic()

        width = 1280 if resolution == "720p" else 854
        height = 720 if resolution == "720p" else 480
        img = Image.new("RGB", (width, height), color=(40, 40, 60))

        buffer = BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        image_data = buffer.getvalue()

        elapsed_ms = int((time.monotonic() - start_time) * 1000)

        return TryOnResult(
            image_data=image_data,
            provider_name=self.get_provider_name(),
            model_name="mock-model",
            resolution=resolution,
            generation_time_ms=elapsed_ms,
            cost_usd=0.0,
            provider_request_id="mock-request-id",
        )

    def get_provider_name(self) -> str:
        return "mock"

    def get_cost_per_generation(self, resolution: str) -> float:
        return 0.0
