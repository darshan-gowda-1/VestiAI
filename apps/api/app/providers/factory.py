"""
VestiAI Provider Factory — Single Source of Truth for AI Engine Selection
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
from app.providers.decart import DecartProvider
from app.providers.free_vton import FreeVTONProvider
from app.providers.gemini import GeminiProvider
from app.providers.mock import MockProvider
from app.providers.remote_gpu import RemoteGPUProvider, clean_worker_token, validate_remote_gpu_url


@dataclass
class RuntimeRemoteGPU:
    """In-memory runtime connection state for Google Colab / external GPU workers."""

    url: str = ""
    token: str = ""
    gpu_name: str = ""
    model_name: str = "fashn-vton-1.5"
    vram_gb: float = 0.0
    strict_only: bool = False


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
            _runtime_gpu.model_name = str(data.get("model_name") or "fashn-vton-1.5")
            _runtime_gpu.vram_gb = float(data.get("vram_gb") or 0.0)
            _runtime_gpu.strict_only = bool(data.get("strict_only", True))
    except Exception:
        pass


_load_runtime_gpu_from_disk()


def set_runtime_remote_gpu(
    url: str,
    token: str = "",
    gpu_name: str = "External CUDA GPU",
    model_name: str = "fashn-vton-1.5",
    vram_gb: float = 0.0,
    strict_only: bool = False,
) -> RuntimeRemoteGPU:
    """Validate and activate an external GPU worker at runtime without restarting FastAPI."""
    safe_url = validate_remote_gpu_url(url)
    with _runtime_lock:
        _runtime_gpu.url = safe_url
        _runtime_gpu.token = clean_worker_token(token)
        _runtime_gpu.gpu_name = gpu_name
        _runtime_gpu.model_name = model_name
        _runtime_gpu.vram_gb = vram_gb
        _runtime_gpu.strict_only = strict_only
        saved = RuntimeRemoteGPU(**_runtime_gpu.__dict__)
        _save_runtime_gpu(saved)
        return saved


def clear_runtime_remote_gpu() -> None:
    """Disconnect the runtime external GPU override."""
    with _runtime_lock:
        _runtime_gpu.url = ""
        _runtime_gpu.token = ""
        _runtime_gpu.gpu_name = ""
        _runtime_gpu.model_name = "fashn-vton-1.5"
        _runtime_gpu.vram_gb = 0.0
        _runtime_gpu.strict_only = False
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
            gpu_name="Configured Cloud GPU",
            model_name="fashn-vton-1.5",
            strict_only=(settings.AI_PROVIDER.lower().strip() == "remote_gpu") or (not settings.REMOTE_GPU_FALLBACK_ENABLED),
        )
    return None


def is_remote_gpu_fallback_allowed() -> bool:
    """Return whether worker may fall back to FreeVTONProvider if External GPU fails."""
    cfg = get_effective_remote_gpu()
    if cfg and cfg.strict_only:
        return False
    return settings.REMOTE_GPU_FALLBACK_ENABLED and settings.AI_PROVIDER.lower().strip() != "remote_gpu"


def get_remote_gpu_status_info() -> dict:
    """Return non-sensitive metadata about the connected remote GPU (never exposing token)."""
    cfg = get_effective_remote_gpu()
    if not cfg:
        return {
            "remote_gpu_configured": False,
            "remote_gpu_host": None,
            "remote_gpu_name": None,
            "remote_gpu_vram_gb": None,
            "remote_gpu_strict": False,
        }
    parsed = urlparse(cfg.url)
    return {
        "remote_gpu_configured": True,
        "remote_gpu_host": parsed.netloc,
        "remote_gpu_name": cfg.gpu_name,
        "remote_gpu_vram_gb": cfg.vram_gb or None,
        "remote_gpu_strict": cfg.strict_only,
    }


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
        return ("free_vton", "fitdit / idm-vton", True)

    remote_cfg = get_effective_remote_gpu()
    if mode == "remote_gpu":
        if not remote_cfg:
            raise ValueError("REMOTE_GPU_URL is not configured")
        return ("remote_gpu", remote_cfg.model_name, True)

    # Auto mode precedence: Connected External GPU -> Gemini Free Tier -> Free Open VTON
    if remote_cfg:
        return ("remote_gpu", remote_cfg.model_name, True)

    if settings.gemini_configured:
        return ("gemini", settings.GEMINI_IMAGE_MODEL, True)

    return ("free_vton", "fitdit / idm-vton", True)


def create_active_provider() -> VirtualTryOnProvider:
    """Instantiate the active virtual try-on provider based on application configuration."""
    provider_name, _, _ = get_active_provider_metadata()

    if provider_name == "mock":
        return MockProvider()
    if provider_name == "remote_gpu":
        cfg = get_effective_remote_gpu()
        if not cfg:
            raise ValueError("External GPU worker is not configured")
        return RemoteGPUProvider(
            base_url=cfg.url,
            token=cfg.token,
            model_label=cfg.model_name,
        )
    if provider_name == "decart":
        return DecartProvider()
    if provider_name == "gemini":
        return GeminiProvider()
    return FreeVTONProvider()
