"""
Unit Tests for VestiAI franciszzj/Leffa Provider & Factory
"""
from io import BytesIO
from typing import cast

import httpx
import pytest
from PIL import Image

from app.core.config import settings
from app.providers.base import TryOnResult
from app.providers.factory import (
    clear_runtime_remote_gpu,
    create_active_provider,
    get_active_provider_metadata,
    set_runtime_remote_gpu,
)
from app.providers.mock import MockProvider
from app.providers.remote_gpu import (
    RemoteGPUProvider,
    format_remote_gpu_error,
    probe_remote_gpu,
    validate_remote_gpu_url,
)


def _make_sample_jpeg(color=(120, 90, 70), size=(256, 256)) -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_sample_mask(size=(256, 256)) -> bytes:
    img = Image.new("L", size, color=255)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_mock_provider_generates_valid_jpeg():
    provider = MockProvider()
    assert provider.get_provider_name() == "mock"
    assert provider.get_cost_per_generation("720p") == 0.0

    result = await provider.generate_tryon(
        person_image=_make_sample_jpeg(),
        garment_image=_make_sample_jpeg((30, 40, 50)),
        prompt="Leffa virtual try-on",
        resolution="720p",
        category="jacket",
    )
    assert isinstance(result, TryOnResult)
    assert result.provider_name == "mock"
    assert result.model_name == "mock-leffa"

    img = Image.open(BytesIO(result.image_data))
    assert img.size == (768, 1024)


def test_factory_routes_only_to_leffa_remote_or_mock(monkeypatch):
    """Verify no legacy CatVTON / ComfyUI / HF Spaces / Gemini / Decart fallbacks exist and Leffa routes cleanly."""
    clear_runtime_remote_gpu()
    monkeypatch.setattr(settings, "ALLOW_MOCK_PROVIDER", False)
    monkeypatch.setattr(settings, "AI_PROVIDER", "auto")
    monkeypatch.setattr(settings, "REMOTE_GPU_URL", "")

    pname, model, is_free = get_active_provider_metadata()
    assert pname == "leffa_remote"
    assert model == "franciszzj-leffa"
    assert is_free is True

    with pytest.raises(ValueError, match="Leffa GPU worker is not connected"):
        create_active_provider()

    set_runtime_remote_gpu(
        url="https://demo-leffa.trycloudflare.com",
        token="tok_leffa_1",
        gpu_name="Tesla T4",
        model_name="franciszzj-leffa",
        vram_gb=15.0,
    )
    try:
        provider = create_active_provider()
        assert isinstance(provider, RemoteGPUProvider)
        assert provider.get_provider_name() == "leffa_remote"
    finally:
        clear_runtime_remote_gpu()


def test_remote_gpu_url_validation_and_error_formatting():
    assert validate_remote_gpu_url("Tunnel URL : https://abc.trycloudflare.com/") == "https://abc.trycloudflare.com"

    with pytest.raises(ValueError, match="Private"):
        validate_remote_gpu_url("http://127.0.0.1:8001")

    with pytest.raises(ValueError, match="webpage URL"):
        validate_remote_gpu_url("https://www.kaggle.com/code/user/notebook")

    assert "HTTP 530" in format_remote_gpu_error(530, "<html>error</html>", "text/html")
    assert "DNS no such host" in format_remote_gpu_error(
        502,
        "Backend error: dial tcp: lookup clean-battery-emacs-faq.trycloudflare.com: no such host",
        "text/plain",
    )
    assert "HTTP 524" in format_remote_gpu_error(524, "timeout", "text/plain")
    assert "HTTP 401" in format_remote_gpu_error(401, "Unauthorized", "application/json")


@pytest.mark.asyncio
async def test_probe_remote_gpu_detects_leffa_worker(monkeypatch):
    """Verify probe_remote_gpu validates /health for vestiai-leffa-worker and rejects legacy payloads."""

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

    async def mock_leffa_get(self, url, headers=None, **kwargs):
        assert headers is not None
        assert headers["X-Worker-Token"] == "tok"
        return MockResp(
            200,
            {
                "status": "healthy",
                "service": "vestiai-leffa-worker",
                "model": "franciszzj-leffa",
                "gpu_name": "Tesla T4",
                "vram_gb": 15.0,
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_leffa_get)
    info = await probe_remote_gpu("https://demo.trycloudflare.com", "Worker Token : tok")
    assert info["service"] == "vestiai-leffa-worker"
    assert info["gpu_name"] == "Tesla T4"

    async def mock_legacy_get(self, url, headers=None, **kwargs):
        return MockResp(200, {"status": "healthy", "service": "vestiai-catvton-worker"})

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_legacy_get)
    with pytest.raises(RuntimeError, match="unrecognized /health payload"):
        await probe_remote_gpu("https://demo.trycloudflare.com")


@pytest.mark.asyncio
async def test_remote_gpu_leffa_async_polling_and_tuning(monkeypatch):
    """Verify RemoteGPUProvider submits mask + Leffa tuning params and polls /tryon/status/{id}."""
    provider = RemoteGPUProvider("https://abc.trycloudflare.com", token="tok_123")
    sample_out = _make_sample_jpeg((60, 80, 100), size=(768, 1024))
    poll_calls = 0

    class AsyncStartResp:
        status_code = 202
        headers = {"content-type": "application/json"}
        text = '{"job_id":"job_leffa_99"}'

        def json(self):
            return {"job_id": "job_leffa_99"}

    class PollPendingResp:
        status_code = 200
        headers = {"content-type": "application/json"}
        text = '{"status":"processing"}'

        def json(self):
            return {"status": "processing"}

    class PollDoneResp:
        status_code = 200
        content = sample_out
        headers = {"content-type": "image/jpeg", "X-Model-Name": "franciszzj-leffa-viton_hd"}
        text = ""

    async def mock_post(self, url, headers=None, files=None, data=None, **kwargs):
        assert url == "https://abc.trycloudflare.com/tryon/async"
        assert files is not None
        assert data is not None
        assert "mask_image" in files
        assert data["leffa_model_type"] == "viton_hd"
        assert data["ref_acceleration"] == "true"
        assert data["repaint"] == "true"
        assert data["preprocess_garment"] == "false"
        assert data["steps"] == "35"
        assert data["scale"] == "2.5"
        assert data["seed"] == "77"
        return AsyncStartResp()

    async def mock_get(self, url, headers=None, **kwargs):
        nonlocal poll_calls
        assert url == "https://abc.trycloudflare.com/tryon/status/job_leffa_99"
        poll_calls += 1
        return PollPendingResp() if poll_calls == 1 else PollDoneResp()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    res = await provider.generate_tryon(
        person_image=_make_sample_jpeg(),
        garment_image=_make_sample_jpeg(),
        prompt="Leffa virtual try-on",
        resolution="720p",
        category="jacket",
        mask_image=_make_sample_mask(),
        leffa_model_type="viton_hd",
        ref_acceleration=True,
        repaint=True,
        preprocess_garment=False,
        steps=35,
        scale=2.5,
        seed=77,
    )
    assert res.provider_name == "leffa_remote"
    assert res.model_name == "franciszzj-leffa-viton_hd"
    assert len(res.image_data) > 100
