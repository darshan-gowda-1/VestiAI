"""
VestiAI AI Provider - Mock (Development & Automated Testing ONLY)
"""
import logging
import time
from io import BytesIO
from typing import Optional

from PIL import Image

from app.providers.base import TryOnResult, VirtualTryOnProvider

logger = logging.getLogger("vestiai.providers.mock")


class MockProvider(VirtualTryOnProvider):
    """Mock virtual try-on provider for automated unit & E2E testing."""

    async def generate_tryon(
        self,
        person_image: bytes,
        garment_image: bytes,
        prompt: str,
        resolution: str = "720p",
        category: str = "jacket",
        garment_description: Optional[str] = None,
        mask_image: Optional[bytes] = None,
        leffa_model_type: str = "auto",
        ref_acceleration: bool = False,
        repaint: bool = False,
        preprocess_garment: bool = False,
        steps: int = 35,
        scale: float = 2.5,
        seed: int = 42,
    ) -> TryOnResult:
        logger.warning("MockProvider is generating a placeholder — NOT for production use")
        start_time = time.monotonic()

        width = 768 if resolution == "720p" else 576
        height = 1024 if resolution == "720p" else 768
        img = Image.new("RGB", (width, height), color=(40, 40, 60))

        buffer = BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        elapsed_ms = int((time.monotonic() - start_time) * 1000)

        return TryOnResult(
            image_data=buffer.getvalue(),
            provider_name=self.get_provider_name(),
            model_name="mock-leffa",
            resolution=resolution,
            generation_time_ms=elapsed_ms,
            cost_usd=0.0,
            provider_request_id="mock-request-id",
        )

    def get_provider_name(self) -> str:
        return "mock"

    def get_cost_per_generation(self, resolution: str) -> float:
        return 0.0
