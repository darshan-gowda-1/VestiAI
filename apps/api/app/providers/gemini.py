"""
VestiAI AI Provider - Google Gemini Image Editing (Optional Free-Tier API Key)
Uses Gemini multimodal image editing (aistudio.google.com) when GEMINI_API_KEY is configured.
"""
import base64
import logging
import time
from typing import Optional

import httpx

from app.core.config import settings
from app.providers.base import TryOnResult, VirtualTryOnProvider
from app.providers.image_utils import normalize_to_jpeg, validate_and_format_output

logger = logging.getLogger("vestiai.providers.gemini")


class GeminiProvider(VirtualTryOnProvider):
    """Google Gemini native image editing virtual try-on provider (AI Studio free tier compatible)."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.model = model or settings.GEMINI_IMAGE_MODEL
        if not self.api_key or self.api_key == "replace_me":
            raise ValueError("GEMINI_API_KEY is not configured")

    async def generate_tryon(
        self,
        person_image: bytes,
        garment_image: bytes,
        prompt: str,
        resolution: str = "720p",
        category: str = "jacket",
        garment_description: Optional[str] = None,
    ) -> TryOnResult:
        if resolution not in ("480p", "720p"):
            raise ValueError(f"Unsupported resolution: {resolution}. Use 480p or 720p.")

        person_b64 = base64.b64encode(normalize_to_jpeg(person_image, max_dim=1536)).decode("ascii")
        garment_b64 = base64.b64encode(normalize_to_jpeg(garment_image, max_dim=1536)).decode("ascii")

        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )

        body = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": (
                                f"Image 1 is the person portrait. Image 2 is the reference {category} garment.\n"
                                f"{prompt}"
                            )
                        },
                        {"inlineData": {"mimeType": "image/jpeg", "data": person_b64}},
                        {"inlineData": {"mimeType": "image/jpeg", "data": garment_b64}},
                    ]
                }
            ],
            "generationConfig": {
                "responseModalities": ["TEXT", "IMAGE"],
            },
        }

        start_time = time.monotonic()

        async with httpx.AsyncClient(timeout=120.0) as client:
            logger.info(
                "Sending try-on request to Gemini (%s, category=%s, resolution=%s)",
                self.model,
                category,
                resolution,
            )
            response = await client.post(
                endpoint,
                headers={
                    "x-goog-api-key": self.api_key,
                    "Content-Type": "application/json",
                },
                json=body,
            )

        elapsed_ms = int((time.monotonic() - start_time) * 1000)

        if response.status_code != 200:
            logger.error("Gemini API error (%d): %s", response.status_code, response.text[:300])
            raise RuntimeError(
                f"Gemini API error ({response.status_code}): {response.text[:200]}"
            )

        data = response.json()
        image_bytes = _extract_gemini_image(data)
        formatted = validate_and_format_output(
            image_bytes,
            provider_label="Gemini Image API",
            resolution=resolution,
        )

        logger.info("Gemini generation complete: %d bytes in %dms", len(formatted), elapsed_ms)
        return TryOnResult(
            image_data=formatted,
            provider_name=self.get_provider_name(),
            model_name=self.model,
            resolution=resolution,
            generation_time_ms=elapsed_ms,
            cost_usd=0.0,
            provider_request_id=data.get("responseId"),
        )

    def get_provider_name(self) -> str:
        return "gemini"

    def get_cost_per_generation(self, resolution: str) -> float:
        return 0.0


def _extract_gemini_image(payload: dict) -> bytes:
    """Extract base64 inline image bytes from a Gemini generateContent JSON response."""
    candidates = payload.get("candidates") or []
    for cand in candidates:
        parts = (cand.get("content") or {}).get("parts") or []
        for part in parts:
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                return base64.b64decode(inline["data"])
    raise RuntimeError("Gemini API did not return an edited image in response candidates")
