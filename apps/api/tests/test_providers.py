"""
Unit Tests for VestiAI ComfyUI_CatVTON_Wrapper Provider, ComfyUI Bridge & Factory
"""
from io import BytesIO
from pathlib import Path
from typing import cast

import httpx
import pytest
from PIL import Image

from app.core.config import settings
from app.providers.base import TryOnResult
from app.providers.comfyui_bridge import (
    build_comfyui_workflow,
    encode_rgba_mask_png,
    load_workflow_json,
)
from app.providers.factory import (
    clear_runtime_remote_gpu,
    create_active_provider,
    get_active_provider_metadata,
    get_remote_gpu_status_info,
    set_runtime_remote_gpu,
)
from app.providers.mock import MockProvider
from app.providers.remote_gpu import (
    CatVTONRemoteProvider,
    RemoteGPUProvider,
    clean_worker_token,
    format_remote_gpu_error,
    probe_remote_gpu,
    validate_remote_gpu_url,
)


def _make_sample_jpeg(color=(160, 120, 100), size=(256, 320)) -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_mock_provider_generates_valid_image():
    """Verify MockProvider produces valid image bytes strictly for tests."""
    provider = MockProvider()
    assert provider.get_provider_name() == "mock"
    assert provider.get_cost_per_generation("720p") == 0.0

    result = await provider.generate_tryon(
        person_image=b"\xff\xd8\xff\xe0" + b"\x00" * 100,
        garment_image=b"\xff\xd8\xff\xe0" + b"\x00" * 100,
        prompt="Test prompt",
        resolution="720p",
        mask_grow=25,
        steps=40,
        cfg=2.5,
        mixed_precision="fp16",
        seed=42,
    )
    assert isinstance(result, TryOnResult)
    assert result.provider_name == "mock"
    assert result.model_name == "mock-catvton"
    assert result.resolution == "720p"
    assert len(result.image_data) > 100
    assert result.cost_usd == 0.0


def test_provider_factory_routes_exclusively_to_catvton_or_test_mock(monkeypatch):
    """Verify no legacy HF Spaces / Gemini / Decart fallbacks exist and CatVTON routes cleanly."""
    clear_runtime_remote_gpu()
    monkeypatch.setattr(settings, "ALLOW_MOCK_PROVIDER", False)
    monkeypatch.setattr(settings, "AI_PROVIDER", "auto")
    monkeypatch.setattr(settings, "REMOTE_GPU_URL", "")

    name, model, is_free = get_active_provider_metadata()
    assert name == "catvton_remote"
    assert model == "comfyui-catvton-wrapper"
    assert is_free is True

    with pytest.raises(ValueError, match="CatVTON GPU worker is not connected"):
        create_active_provider()

    set_runtime_remote_gpu(
        "https://demo-kaggle.trycloudflare.com",
        "secret",
        "Tesla T4",
        "comfyui-catvton-wrapper",
        15.0,
        mode="direct",
    )
    try:
        provider = create_active_provider()
        assert isinstance(provider, CatVTONRemoteProvider)
        assert provider.mode == "direct"
        info = get_remote_gpu_status_info()
        assert info["remote_gpu_mode"] == "direct"
        assert info["remote_gpu_name"] == "Tesla T4"
    finally:
        clear_runtime_remote_gpu()


def test_remote_gpu_url_validation_and_error_formatting():
    """Verify SSRF URL filtering, label cleanup, and clear HTML/HTTP tunnel diagnostics."""
    assert validate_remote_gpu_url("Tunnel URL : https://abc-xyz.trycloudflare.com/") == "https://abc-xyz.trycloudflare.com"
    assert clean_worker_token("Worker Token : tok_abc_123 \n") == "tok_abc_123"

    with pytest.raises(ValueError, match="Blocked"):
        validate_remote_gpu_url("http://169.254.169.254/latest/meta-data")
    with pytest.raises(ValueError, match="webpage URL"):
        validate_remote_gpu_url("https://kaggle.com/code/demo/notebook")

    msg_530 = format_remote_gpu_error(530, "<!doctype html><html><body>Offline</body></html>", "text/html")
    assert "offline or disconnected (HTTP 530)" in msg_530
    msg_json = format_remote_gpu_error(500, '{"detail":"CUDA OOM"}', "application/json")
    assert "CUDA OOM" in msg_json


@pytest.mark.asyncio
async def test_probe_remote_gpu_detects_direct_and_comfyui(monkeypatch):
    """Verify probe_remote_gpu handles both direct worker /health and ComfyUI /system_stats."""

    class MockResp:
        def __init__(self, status_code, payload=None, text="", content_type="application/json"):
            self.status_code = status_code
            self._payload = payload
            self.text = text or ("" if payload is None else str(payload))
            self.headers = {"content-type": content_type}

        def json(self):
            if self._payload is None:
                raise ValueError("Invalid JSON")
            return self._payload

        def raise_for_status(self):
            if self.status_code >= 400:
                req = httpx.Request("GET", "https://demo.trycloudflare.com")
                raise httpx.HTTPStatusError("err", request=req, response=cast(httpx.Response, self))

    # 1. Direct PyTorch Kaggle/Colab worker
    async def mock_direct_get(self, url, headers=None, **kwargs):
        assert headers is not None
        assert headers["X-Worker-Token"] == "tok"
        return MockResp(
            200,
            {
                "status": "healthy",
                "service": "vestiai-catvton-worker",
                "model": "comfyui-catvton-wrapper",
                "gpu_name": "Tesla T4",
                "vram_gb": 15.0,
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_direct_get)
    direct_info = await probe_remote_gpu("https://demo.trycloudflare.com", "Worker Token : tok")
    assert direct_info["mode"] == "direct"
    assert direct_info["gpu_name"] == "Tesla T4"

    # 2. ComfyUI + CatVTONWrapper bridge server (/health -> 404, /system_stats + /object_info/CatVTONWrapper)
    async def mock_comfy_get(self, url, headers=None, **kwargs):
        if url.endswith("/health"):
            return MockResp(404, text="Not Found", content_type="text/plain")
        if url.endswith("/system_stats"):
            return MockResp(200, {"system": {"os": "posix"}, "devices": [{"name": "NVIDIA L4", "vram_total": 24000000000}]})
        if url.endswith("/object_info/CatVTONWrapper"):
            return MockResp(200, {"CatVTONWrapper": {"input": {}}}, text='{"CatVTONWrapper":{}}')
        raise AssertionError(f"Unexpected URL {url}")

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_comfy_get)
    comfy_info = await probe_remote_gpu("https://comfy.trycloudflare.com")
    assert comfy_info["mode"] == "comfyui"
    assert comfy_info["gpu_name"] == "NVIDIA L4"
    assert comfy_info["vram_gb"] == 24.0


@pytest.mark.asyncio
async def test_remote_gpu_direct_worker_async_polling_and_tuning(monkeypatch):
    """Verify Direct CatVTON Worker submits mask + mask_grow/steps/cfg/precision/seed and polls cleanly."""
    provider = RemoteGPUProvider("https://abc.trycloudflare.com", token="tok_123", mode="direct")
    sample_out = _make_sample_jpeg((60, 80, 100), size=(768, 1024))
    poll_calls = 0

    class AsyncStartResp:
        status_code = 202
        headers = {"content-type": "application/json"}
        text = '{"job_id":"job_99"}'

        def json(self):
            return {"job_id": "job_99"}

    class PollPendingResp:
        status_code = 200
        headers = {"content-type": "application/json"}
        text = '{"status":"processing"}'

        def json(self):
            return {"status": "processing"}

    class PollDoneResp:
        status_code = 200
        content = sample_out
        headers = {"content-type": "image/jpeg", "X-Model-Name": "comfyui-catvton-wrapper"}
        text = ""

    async def mock_post(self, url, headers=None, files=None, data=None, **kwargs):
        assert url == "https://abc.trycloudflare.com/tryon/async"
        assert files is not None
        assert data is not None
        assert "mask_image" in files
        assert data["mask_grow"] == "30"
        assert data["steps"] == "35"
        assert data["cfg"] == "2.5"
        assert data["mixed_precision"] == "fp16"
        assert data["seed"] == "77"
        return AsyncStartResp()

    async def mock_get(self, url, headers=None, **kwargs):
        nonlocal poll_calls
        assert url == "https://abc.trycloudflare.com/tryon/status/job_99"
        poll_calls += 1
        return PollPendingResp() if poll_calls == 1 else PollDoneResp()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    res = await provider.generate_tryon(
        person_image=_make_sample_jpeg(),
        garment_image=_make_sample_jpeg(),
        mask_image=_make_sample_jpeg((255, 255, 255)),
        prompt="Wear blazer",
        resolution="720p",
        category="jacket",
        mask_grow=30,
        steps=35,
        cfg=2.5,
        mixed_precision="fp16",
        seed=77,
    )
    assert poll_calls == 2
    assert res.provider_name == "catvton_remote"
    assert res.model_name == "colab:comfyui-catvton-wrapper"


def test_comfyui_workflow_patching_and_mask_encoding():
    """Verify ComfyUI API workflow patching from default infra/comfyui/workflows files without mutating template."""
    repo_root = Path(__file__).resolve().parents[3]
    template = load_workflow_json(repo_root / "infra" / "comfyui" / "workflows" / "catvton_api.json")
    mapping = load_workflow_json(repo_root / "infra" / "comfyui" / "workflows" / "node_map.json")

    patched = build_comfyui_workflow(
        template,
        mapping,
        {"person_image": "vestiai/p.jpg", "garment_image": "vestiai/g.jpg", "mask_image": "vestiai/m.png"},
        {"mask_grow": 18, "precision": "fp16", "seed": 99, "steps": 30, "cfg": 3.0},
    )
    assert patched["2"]["inputs"]["image"] == "vestiai/p.jpg"
    assert patched["7"]["inputs"]["image"] == "vestiai/g.jpg"
    assert patched["10"]["inputs"]["image"] == "vestiai/m.png"
    assert patched["1"]["inputs"]["mask_grow"] == 18
    assert patched["1"]["inputs"]["mixed_precision"] == "fp16"
    assert patched["1"]["inputs"]["seed"] == 99
    assert patched["1"]["inputs"]["steps"] == 30
    assert patched["1"]["inputs"]["cfg"] == 3.0
    assert template["2"]["inputs"]["image"] == "person.png"

    rgba_bytes = encode_rgba_mask_png(None, (200, 300), "jacket")
    mask_img = Image.open(BytesIO(rgba_bytes))
    assert mask_img.mode == "RGBA"
    assert mask_img.size == (200, 300)


@pytest.mark.asyncio
async def test_comfyui_bridge_end_to_end_execution(monkeypatch):
    """Verify ComfyUI bridge uploads person/garment/mask, queues workflow, polls history, and downloads output."""
    provider = RemoteGPUProvider("https://comfy.trycloudflare.com", mode="comfyui")
    sample_out = _make_sample_jpeg((110, 120, 130), size=(768, 1024))

    class JsonResp:
        def __init__(self, payload, status_code=200):
            self.status_code = status_code
            self._payload = payload
            self.text = str(payload)

        def json(self):
            return self._payload

        def raise_for_status(self):
            if self.status_code >= 400:
                req = httpx.Request("GET", "https://comfy.trycloudflare.com")
                raise httpx.HTTPStatusError("err", request=req, response=cast(httpx.Response, self))

    class BytesResp:
        status_code = 200
        content = sample_out

        def raise_for_status(self):
            pass

    async def mock_post(self, url, files=None, json=None, **kwargs):
        if url.endswith("/upload/image"):
            assert files is not None
            filename = files["image"][0]
            return JsonResp({"name": filename, "subfolder": "vestiai"})
        if url.endswith("/prompt"):
            assert json is not None
            assert json["prompt"]["1"]["class_type"] == "CatVTONWrapper"
            return JsonResp({"prompt_id": "prompt_abc_1"})
        raise AssertionError(f"Unexpected POST {url}")

    async def mock_get(self, url, params=None, **kwargs):
        if url.endswith("/history/prompt_abc_1"):
            return JsonResp(
                {
                    "prompt_abc_1": {
                        "status": {"status_str": "success", "completed": True},
                        "outputs": {"8": {"images": [{"filename": "out_001.png", "subfolder": "", "type": "output"}]}},
                    }
                }
            )
        if url.endswith("/view"):
            assert params is not None
            assert params["filename"] == "out_001.png"
            return BytesResp()
        raise AssertionError(f"Unexpected GET {url}")

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    res = await provider.generate_tryon(
        person_image=_make_sample_jpeg(),
        garment_image=_make_sample_jpeg(),
        prompt="CatVTON tryon",
        resolution="720p",
        category="shirt",
        steps=25,
    )
    assert res.provider_name == "catvton_remote"
    assert res.model_name == "comfyui:catvton-wrapper"
    assert res.provider_request_id == "prompt_abc_1"
    assert len(res.image_data) > 1000
