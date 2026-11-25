"""
VestiAI AI Provider - Abstract Base
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class TryOnResult:
    """Result from a virtual try-on generation."""
    image_data: bytes
    provider_name: str
    model_name: str
    resolution: str
    generation_time_ms: int
    cost_usd: float
    provider_request_id: Optional[str] = None


class VirtualTryOnProvider(ABC):
    """Abstract base class for virtual try-on AI providers."""

    @abstractmethod
    async def generate_tryon(
        self,
        person_image: bytes,
        garment_image: bytes,
        prompt: str,
        resolution: str = "720p",
        category: str = "jacket",
        garment_description: Optional[str] = None,
    ) -> TryOnResult:
        """
        Generate a virtual try-on image.

        Args:
            person_image: Original person photograph bytes
            garment_image: Garment reference image bytes
            prompt: Full multimodal editing instruction prompt
            resolution: Output resolution (480p or 720p)
            category: Normalized garment category slug
            garment_description: Concise garment-only text description for VTON encoders

        Returns:
            TryOnResult with generated image data and metadata
        """
        pass

    @abstractmethod
    def get_provider_name(self) -> str:
        """Return the provider's identifier string."""
        pass

    @abstractmethod
    def get_cost_per_generation(self, resolution: str) -> float:
        """Return the cost in USD for a single generation at the given resolution."""
        pass
