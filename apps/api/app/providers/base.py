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
    densepose_image: Optional[bytes] = None
    mask_image: Optional[bytes] = None
    leffa_model_variant: Optional[str] = None
    inference_breakdown: Optional[dict[str, float]] = None


class VirtualTryOnProvider(ABC):
    """Abstract base class for virtual try-on AI providers (franciszzj/Leffa)."""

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
        leffa_model_type: str = "auto",
        ref_acceleration: bool = False,
        repaint: bool = False,
        preprocess_garment: bool = False,
        steps: int = 35,
        scale: float = 2.5,
        seed: int = 42,
    ) -> TryOnResult:
        """Generate a virtual try-on image using franciszzj/Leffa or test mock."""
        pass

    @abstractmethod
    def get_provider_name(self) -> str:
        """Return the provider's identifier string."""
        pass

    @abstractmethod
    def get_cost_per_generation(self, resolution: str) -> float:
        """Return the cost in USD for a single generation at the given resolution."""
        pass
