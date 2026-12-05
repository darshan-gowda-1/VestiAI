"""
VestiAI AI Provider - Mock (Development & Automated Testing ONLY)
"""
import logging
import time
from io import BytesIO
from typing import Optional

from PIL import Image, ImageDraw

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
        img = Image.new("RGB", (width, height), color=(24, 24, 30))

        # Generate synthetic DensePose-style diagnostic map for explainability tests
        dp_img = Image.new("RGB", (width, height), color=(18, 22, 48))
        draw = ImageDraw.Draw(dp_img)
        draw.ellipse([int(width * 0.4), int(height * 0.08), int(width * 0.6), int(height * 0.22)], fill=(210, 175, 117))
        draw.rounded_rectangle(
            [int(width * 0.28), int(height * 0.23), int(width * 0.72), int(height * 0.65)],
            radius=28,
            fill=(70, 145, 220),
        )
        dp_buf = BytesIO()
        dp_img.save(dp_buf, format="PNG")

        buffer = BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        elapsed_ms = max(1, int((time.monotonic() - start_time) * 1000))

        cat_norm = (category or "jacket").lower()
        variant = (
            leffa_model_type
            if leffa_model_type in ("viton_hd", "dress_code")
            else ("dress_code" if cat_norm in ("dress", "trousers", "skirt") else "viton_hd")
        )

        return TryOnResult(
            image_data=buffer.getvalue(),
            provider_name=self.get_provider_name(),
            model_name="mock-leffa",
            resolution=resolution,
            generation_time_ms=elapsed_ms,
            cost_usd=0.0,
            provider_request_id="mock-request-id",
            densepose_image=dp_buf.getvalue(),
            leffa_model_variant=variant,
            inference_breakdown={
                "densepose_ms": 120.0,
                "parsing_ms": 95.0,
                "diffusion_ms": float(elapsed_ms),
            },
        )

    def get_provider_name(self) -> str:
        return "mock"

    def get_cost_per_generation(self, resolution: str) -> float:
        return 0.0
