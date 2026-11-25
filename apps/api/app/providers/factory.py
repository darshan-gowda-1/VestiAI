"""
VestiAI Provider Factory — Single Source of Truth for AI Engine Selection
"""
from app.core.config import settings
from app.providers.base import VirtualTryOnProvider
from app.providers.decart import DecartProvider
from app.providers.free_vton import FreeVTONProvider
from app.providers.gemini import GeminiProvider
from app.providers.mock import MockProvider


def get_active_provider_metadata() -> tuple[str, str, bool]:
    """
    Resolve active provider identifier, display model string, and whether it runs free.
    Returns: (provider_name, model_name, is_free_tier)
    """
    mode = (settings.AI_PROVIDER or "auto").lower().strip()

    if mode == "mock" or (settings.ALLOW_MOCK_PROVIDER and not settings.is_production):
        return ("mock", "mock-model", True)

    if mode == "decart":
        return ("decart", settings.DECART_IMAGE_MODEL, False)

    if mode == "gemini":
        return ("gemini", settings.GEMINI_IMAGE_MODEL, True)

    if mode == "free_vton":
        return ("free_vton", "idm-vton / ootdiffusion", True)

    # Auto mode: prefer user's optional free Gemini key if configured, else 100% free Open VTON
    if settings.gemini_configured:
        return ("gemini", settings.GEMINI_IMAGE_MODEL, True)

    return ("free_vton", "idm-vton / ootdiffusion", True)


def create_active_provider() -> VirtualTryOnProvider:
    """Instantiate the active virtual try-on provider based on application configuration."""
    provider_name, _, _ = get_active_provider_metadata()

    if provider_name == "mock":
        return MockProvider()
    if provider_name == "decart":
        return DecartProvider()
    if provider_name == "gemini":
        return GeminiProvider()
    return FreeVTONProvider()
