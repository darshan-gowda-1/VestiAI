"""
VestiAI Provider Factory — Exclusive franciszzj/Leffa Router + Automated Test Mock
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
    """Runtime connection state for Kaggle/Colab franciszzj/Leffa worker."""

    url: str = ""
    token: str = ""
    gpu_name: str = ""
    model_name: str = "franciszzj-leffa"
    vram_gb: float = 0.0
    video_i2v_enabled: bool = False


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
            _runtime_gpu.model_name = str(data.get("model_name") or "franciszzj-leffa")
            _runtime_gpu.vram_gb = float(data.get("vram_gb") or 0.0)
            _runtime_gpu.video_i2v_enabled = bool(data.get("video_i2v_enabled", False))
    except Exception:
        pass


_load_runtime_gpu_from_disk()


def set_runtime_remote_gpu(
    url: str,
    token: str = "",
    gpu_name: str = "External CUDA GPU",
    model_name: str = "franciszzj-leffa",
    vram_gb: float = 0.0,
    video_i2v_enabled: bool = False,
) -> RuntimeRemoteGPU:
    """Validate and activate the franciszzj/Leffa GPU worker."""
    safe_url = validate_remote_gpu_url(url)
    with _runtime_lock:
        _runtime_gpu.url = safe_url
        _runtime_gpu.token = clean_worker_token(token)
        _runtime_gpu.gpu_name = gpu_name
        _runtime_gpu.model_name = model_name
        _runtime_gpu.vram_gb = vram_gb
        _runtime_gpu.video_i2v_enabled = video_i2v_enabled
        saved = RuntimeRemoteGPU(**_runtime_gpu.__dict__)
        _save_runtime_gpu(saved)
        return saved


def clear_runtime_remote_gpu() -> None:
    """Disconnect the runtime Leffa GPU worker."""
    with _runtime_lock:
        _runtime_gpu.url = ""
        _runtime_gpu.token = ""
        _runtime_gpu.gpu_name = ""
        _runtime_gpu.model_name = "franciszzj-leffa"
        _runtime_gpu.vram_gb = 0.0
        _runtime_gpu.video_i2v_enabled = False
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
            gpu_name="Configured Leffa GPU",
            model_name="franciszzj-leffa",
        )
    return None


def get_remote_gpu_status_info() -> dict:
    """Return non-sensitive metadata about the connected Leffa GPU worker."""
    cfg = get_effective_remote_gpu()
    if not cfg:
        return {
            "remote_gpu_configured": False,
            "remote_gpu_host": None,
            "remote_gpu_name": None,
            "remote_gpu_vram_gb": None,
            "remote_gpu_video_enabled": False,
        }
    parsed = urlparse(cfg.url)
    return {
        "remote_gpu_configured": True,
        "remote_gpu_host": parsed.netloc,
        "remote_gpu_name": cfg.gpu_name,
        "remote_gpu_vram_gb": cfg.vram_gb or None,
        "remote_gpu_video_enabled": bool(cfg.video_i2v_enabled),
    }


def get_active_provider_metadata() -> tuple[str, str, bool]:
    """
    Resolve active provider identifier, display model string, and whether it runs free.
    Returns: (provider_name, model_name, is_free_tier)
    """
    mode = (settings.AI_PROVIDER or "auto").lower().strip()

    if mode == "mock" or (settings.ALLOW_MOCK_PROVIDER and not settings.is_production):
        return ("mock", "mock-leffa", True)

    remote_cfg = get_effective_remote_gpu()
    if remote_cfg:
        return ("leffa_remote", remote_cfg.model_name, True)

    return ("leffa_remote", "franciszzj-leffa", True)


def create_active_provider() -> VirtualTryOnProvider:
    """Instantiate the active franciszzj/Leffa provider (or MockProvider in pytest)."""
    provider_name, _, _ = get_active_provider_metadata()

    if provider_name == "mock":
        return MockProvider()

    cfg = get_effective_remote_gpu()
    if not cfg:
        raise ValueError(
            "Leffa GPU worker is not connected. Launch infra/leffa/kaggle_leffa_cell.py "
            "on Kaggle or Google Colab and connect it in Studio."
        )
    return RemoteGPUProvider(
        base_url=cfg.url,
        token=cfg.token,
        model_label=cfg.model_name,
    )
