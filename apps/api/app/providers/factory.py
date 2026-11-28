"""
VestiAI Provider Factory — Exclusive ComfyUI_CatVTON_Wrapper Router + Automated Test Mock
"""
import json
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from app.core.config import settings
from app.providers.base import VirtualTryOnProvider
from app.providers.mock import MockProvider
from app.providers.remote_gpu import RemoteGPUProvider, clean_worker_token, validate_remote_gpu_url


@dataclass
class RuntimeRemoteGPU:
    """Runtime connection state for Kaggle/Colab CatVTON Wrapper worker or ComfyUI bridge."""

    url: str = ""
    token: str = ""
    gpu_name: str = ""
    model_name: str = "comfyui-catvton-wrapper"
    mode: str = "direct"
    vram_gb: float = 0.0


_runtime_lock = threading.Lock()
_runtime_gpu = RuntimeRemoteGPU()


def _runtime_config_path() -> Path:
    return Path(__file__).resolve().parents[2] / ".local_storage" / "remote_gpu_config.json"


def _save_runtime_gpu(cfg: RuntimeRemoteGPU) -> None:
    if "PYTEST_CURRENT_TEST" in os.environ:
        return
    try:
        path = _runtime_config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cfg.__dict__), encoding="utf-8")
    except OSError:
        pass


def _delete_runtime_gpu_file() -> None:
    if "PYTEST_CURRENT_TEST" in os.environ:
        return
    try:
        path = _runtime_config_path()
        if path.exists():
            path.unlink()
    except OSError:
        pass


def _load_runtime_gpu_from_disk() -> None:
    if "PYTEST_CURRENT_TEST" in os.environ:
        return
    try:
        path = _runtime_config_path()
        if not path.exists():
            return
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("url"):
            _runtime_gpu.url = validate_remote_gpu_url(str(data["url"]))
            _runtime_gpu.token = clean_worker_token(str(data.get("token") or ""))
            _runtime_gpu.gpu_name = str(data.get("gpu_name") or "External CUDA GPU")
            _runtime_gpu.model_name = str(data.get("model_name") or "comfyui-catvton-wrapper")
            _runtime_gpu.mode = str(data.get("mode") or "direct")
            _runtime_gpu.vram_gb = float(data.get("vram_gb") or 0.0)
    except Exception:
        pass


_load_runtime_gpu_from_disk()


def set_runtime_remote_gpu(
    url: str,
    token: str = "",
    gpu_name: str = "External CUDA GPU",
    model_name: str = "comfyui-catvton-wrapper",
    vram_gb: float = 0.0,
    mode: str = "direct",
) -> RuntimeRemoteGPU:
    """Validate and activate the ComfyUI_CatVTON_Wrapper GPU worker or ComfyUI bridge."""
    safe_url = validate_remote_gpu_url(url)
    with _runtime_lock:
        _runtime_gpu.url = safe_url
        _runtime_gpu.token = clean_worker_token(token)
        _runtime_gpu.gpu_name = gpu_name
        _runtime_gpu.model_name = model_name
        _runtime_gpu.mode = mode if mode in ("direct", "comfyui") else "direct"
        _runtime_gpu.vram_gb = vram_gb
        saved = RuntimeRemoteGPU(**_runtime_gpu.__dict__)
        _save_runtime_gpu(saved)
        return saved


def clear_runtime_remote_gpu() -> None:
    """Disconnect the runtime CatVTON GPU worker."""
    with _runtime_lock:
        _runtime_gpu.url = ""
        _runtime_gpu.token = ""
        _runtime_gpu.gpu_name = ""
        _runtime_gpu.model_name = "comfyui-catvton-wrapper"
        _runtime_gpu.mode = "direct"
        _runtime_gpu.vram_gb = 0.0
        _delete_runtime_gpu_file()


def get_effective_remote_gpu() -> Optional[RuntimeRemoteGPU]:
    """Return runtime-connected GPU config if present, else .env REMOTE_GPU_URL config."""
    with _runtime_lock:
        if _runtime_gpu.url:
            return RuntimeRemoteGPU(**_runtime_gpu.__dict__)

    if settings.remote_gpu_configured:
        return RuntimeRemoteGPU(
            url=validate_remote_gpu_url(settings.REMOTE_GPU_URL),
            token=clean_worker_token(settings.REMOTE_GPU_TOKEN),
            gpu_name="Configured CatVTON GPU",
            model_name="comfyui-catvton-wrapper",
            mode="direct",
        )
    return None


def get_remote_gpu_status_info() -> dict:
    """Return non-sensitive metadata about the connected CatVTON GPU / ComfyUI bridge."""
    cfg = get_effective_remote_gpu()
    if not cfg:
        return {
            "remote_gpu_configured": False,
            "remote_gpu_host": None,
            "remote_gpu_name": None,
            "remote_gpu_vram_gb": None,
            "remote_gpu_mode": None,
        }
    parsed = urlparse(cfg.url)
    return {
        "remote_gpu_configured": True,
        "remote_gpu_host": parsed.netloc,
        "remote_gpu_name": cfg.gpu_name,
        "remote_gpu_vram_gb": cfg.vram_gb or None,
        "remote_gpu_mode": cfg.mode,
    }


def get_active_provider_metadata() -> tuple[str, str, bool]:
    """
    Resolve active provider identifier, display model string, and whether it runs free.
    Returns: (provider_name, model_name, is_free_tier)
    """
    mode = (settings.AI_PROVIDER or "auto").lower().strip()

    if mode == "mock" or (settings.ALLOW_MOCK_PROVIDER and not settings.is_production):
        return ("mock", "mock-catvton", True)

    remote_cfg = get_effective_remote_gpu()
    if remote_cfg:
        return ("catvton_remote", remote_cfg.model_name, True)

    return ("catvton_remote", "comfyui-catvton-wrapper", True)


def create_active_provider() -> VirtualTryOnProvider:
    """Instantiate the active ComfyUI_CatVTON_Wrapper provider (or MockProvider in pytest)."""
    provider_name, _, _ = get_active_provider_metadata()

    if provider_name == "mock":
        return MockProvider()

    cfg = get_effective_remote_gpu()
    if not cfg:
        raise ValueError(
            "CatVTON GPU worker is not connected. Launch infra/catvton/kaggle_catvton_wrapper_cell.py "
            "(or a ComfyUI server with ComfyUI_CatVTON_Wrapper) and connect it in Studio."
        )
    return RemoteGPUProvider(
        base_url=cfg.url,
        token=cfg.token,
        model_label=cfg.model_name,
        mode=cfg.mode,
    )
