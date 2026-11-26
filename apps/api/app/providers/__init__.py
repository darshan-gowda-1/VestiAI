"""VestiAI AI Providers Package"""
from app.providers.base import TryOnResult, VirtualTryOnProvider
from app.providers.decart import DecartProvider
from app.providers.factory import (
    clear_runtime_remote_gpu,
    create_active_provider,
    get_active_provider_metadata,
    get_remote_gpu_status_info,
    set_runtime_remote_gpu,
)
from app.providers.free_vton import FreeVTONProvider
from app.providers.gemini import GeminiProvider
from app.providers.mock import MockProvider
from app.providers.remote_gpu import RemoteGPUProvider

__all__ = [
    "TryOnResult",
    "VirtualTryOnProvider",
    "DecartProvider",
    "FreeVTONProvider",
    "GeminiProvider",
    "MockProvider",
    "RemoteGPUProvider",
    "create_active_provider",
    "get_active_provider_metadata",
    "get_remote_gpu_status_info",
    "set_runtime_remote_gpu",
    "clear_runtime_remote_gpu",
]
