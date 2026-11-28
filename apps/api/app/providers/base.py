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
    """Abstract base class for virtual try-on AI providers (ComfyUI_CatVTON_Wrapper)."""

    @abstractmethod
    async def generate_tryon(
        self,
        person_image: bytes,
        garment_image: bytes,
        prompt: str,
        resolution: str = "720p",
        category: str = "jacket",
        garment_description: Optional[str] = None,
        mask_image: Optional[bytes] = None,
        mask_grow: int = 25,
        steps: int = 40,
        cfg: float = 2.5,
        mixed_precision: str = "fp16",
        seed: int = 42,
    ) -> TryOnResult:
        """Generate a virtual try-on image using ComfyUI_CatVTON_Wrapper or test mock."""
        pass

    @abstractmethod
    def get_provider_name(self) -> str:
        """Return the provider's identifier string."""
        pass

    @abstractmethod
    def get_cost_per_generation(self, resolution: str) -> float:
        """Return the cost in USD for a single generation at the given resolution."""
        pass
