"""VestiAI AI Providers Package (ComfyUI_CatVTON_Wrapper + Mock)"""
from app.providers.base import TryOnResult, VirtualTryOnProvider
from app.providers.comfyui_bridge import ComfyUIClient, build_comfyui_workflow
from app.providers.factory import (
    clear_runtime_remote_gpu,
    create_active_provider,
    get_active_provider_metadata,
    get_remote_gpu_status_info,
    set_runtime_remote_gpu,
)
from app.providers.mock import MockProvider
from app.providers.remote_gpu import CatVTONRemoteProvider, RemoteGPUProvider

__all__ = [
    "TryOnResult",
    "VirtualTryOnProvider",
    "ComfyUIClient",
    "build_comfyui_workflow",
    "MockProvider",
    "RemoteGPUProvider",
    "CatVTONRemoteProvider",
    "create_active_provider",
    "get_active_provider_metadata",
    "get_remote_gpu_status_info",
    "set_runtime_remote_gpu",
    "clear_runtime_remote_gpu",
]
