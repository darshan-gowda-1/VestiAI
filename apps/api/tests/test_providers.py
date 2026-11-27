"""
Unit Tests for Virtual Try-On AI Providers & Provider Factory
"""
import base64
from io import BytesIO
import pytest
from PIL import Image

from app.core.config import settings
from app.providers.base import TryOnResult
from app.providers.decart import DECART_PRICING, DecartProvider
from app.providers.factory import (
    clear_runtime_remote_gpu,
    create_active_provider,
    get_active_provider_metadata,
    is_remote_gpu_fallback_allowed,
    set_runtime_remote_gpu,
)
from app.providers.free_vton import (
    SPACE_REGISTRY,
    FreeVTONProvider,
    _resolve_safe_result_url,
    select_spaces_for_category,
)
from app.providers.gemini import GeminiProvider
from app.providers.mock import MockProvider
from app.providers.remote_gpu import RemoteGPUProvider, validate_remote_gpu_url


def _make_sample_jpeg(color=(160, 120, 100), size=(256, 320)) -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_mock_provider_generates_valid_image():
    """Verify MockProvider produces a valid image result with correct metadata."""
    provider = MockProvider()
    assert provider.get_provider_name() == "mock"
    assert provider.get_cost_per_generation("720p") == 0.0

    dummy_person = b"\xff\xd8\xff\xe0" + b"\x00" * 100
    dummy_garment = b"\xff\xd8\xff\xe0" + b"\x00" * 100

    result = await provider.generate_tryon(
        person_image=dummy_person,
        garment_image=dummy_garment,
        prompt="Test prompt",
        resolution="720p",
    )

    assert isinstance(result, TryOnResult)
    assert result.provider_name == "mock"
    assert result.resolution == "720p"
    assert len(result.image_data) > 100
    assert result.cost_usd == 0.0


def test_decart_pricing_structure():
    """Verify Decart published pricing matches documentation ($0.01 / 480p, $0.02 / 720p)."""
    assert DECART_PRICING["480p"] == 0.01
    assert DECART_PRICING["720p"] == 0.02


def test_decart_provider_requires_api_key():
    """Verify DecartProvider raises ValueError when API key is missing."""
    with pytest.raises(ValueError, match="DECART_API_KEY is not configured"):
        DecartProvider(api_key="")


def test_gemini_provider_requires_api_key():
    """Verify GeminiProvider raises ValueError when API key is missing."""
    with pytest.raises(ValueError, match="GEMINI_API_KEY is not configured"):
        GeminiProvider(api_key="")


def test_free_vton_category_routing():
    """Verify category-specialized routing sends outerwear/dresses/bottoms to FitDiT and shirts to IDM-VTON."""
    jacket = [s.key for s in select_spaces_for_category("jacket")]
    assert jacket[0] == "fitdit_outerwear"
    assert "leffa_hd" in jacket
    assert "idm_vton" in jacket

    shirt = [s.key for s in select_spaces_for_category("shirt")]
    assert shirt[0] == "idm_vton"
    assert "leffa_hd" in shirt
    assert "nymbo_vton" in shirt

    dress = [s.key for s in select_spaces_for_category("dress")]
    assert dress[0] == "fitdit_dress"
    assert "leffa_dc" in dress
    assert "ootd_dc" in dress

    trousers = [s.key for s in select_spaces_for_category("trousers")]
    assert trousers[0] == "fitdit_lower"
    assert "leffa_dc" in trousers


def test_free_vton_blocks_untrusted_result_origin():
    """Verify SSRF protection rejects result URLs pointing away from the Space host."""
    space = SPACE_REGISTRY["idm_vton"]
    with pytest.raises(RuntimeError, match="Blocked unexpected image host"):
        _resolve_safe_result_url(space, {"url": "https://evil.example.com/payload.png"})


@pytest.mark.asyncio
async def test_free_vton_provider_failover_and_output(monkeypatch):
    """Verify FreeVTONProvider fails over cleanly when primary space hits quota and outputs valid JPEG."""
    provider = FreeVTONProvider()
    assert provider.get_provider_name() == "free_vton"
    assert provider.get_cost_per_generation("480p") == 0.0

    person = _make_sample_jpeg((190, 160, 140))
    garment = _make_sample_jpeg((30, 50, 80))
    sample_output = _make_sample_jpeg((90, 100, 120), size=(768, 1024))
    calls = []

    async def mock_run_space(self, space, person_jpeg, garment_jpeg, category, garment_description):
        calls.append((space.key, garment_description))
        if space.key == "idm_vton":
            raise RuntimeError("ZeroGPU anonymous quota exceeded")
        return sample_output, f"{space.space_id}:evt_test_123"

    monkeypatch.setattr(FreeVTONProvider, "_run_space", mock_run_space)

    result = await provider.generate_tryon(
        person_image=person,
        garment_image=garment,
        prompt="Edit the clothing worn by the person...",
        resolution="480p",
        category="shirt",
        garment_description="Brushed Oxford Poplin Shirt",
    )

    assert calls == [
        ("idm_vton", "Brushed Oxford Poplin Shirt"),
        ("leffa_hd", "Brushed Oxford Poplin Shirt"),
    ]
    assert result.provider_name == "free_vton"
    assert result.model_name == "leffa-viton-hd"
    assert result.cost_usd == 0.0
    assert result.resolution == "480p"
    out_img = Image.open(BytesIO(result.image_data))
    assert max(out_img.size) <= 720


@pytest.mark.asyncio
async def test_gemini_provider_extracts_inline_image(monkeypatch):
    """Verify GeminiProvider formats request properly and extracts base64 inlineData."""
    import httpx

    provider = GeminiProvider(api_key="test_gemini_key", model="gemini-2.5-flash-image")
    sample_out = _make_sample_jpeg((70, 90, 110), size=(600, 800))
    encoded = base64.b64encode(sample_out).decode("ascii")

    class FakeResp:
        status_code = 200
        text = "ok"

        def json(self):
            return {
                "responseId": "gem_req_1",
                "candidates": [
                    {"content": {"parts": [{"inlineData": {"mimeType": "image/jpeg", "data": encoded}}]}}
                ],
            }

    async def mock_post(self, url, headers=None, json=None, **kwargs):
        assert headers is not None
        assert headers["x-goog-api-key"] == "test_gemini_key"
        return FakeResp()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    result = await provider.generate_tryon(
        person_image=_make_sample_jpeg(),
        garment_image=_make_sample_jpeg(),
        prompt="Wear blazer",
        resolution="720p",
        category="jacket",
    )
    assert result.provider_name == "gemini"
    assert result.cost_usd == 0.0
    assert result.provider_request_id == "gem_req_1"


def test_provider_factory_defaults_to_free_vton_without_keys(monkeypatch):
    """Verify zero-config defaults run FreeVTONProvider for free rather than requiring Decart."""
    clear_runtime_remote_gpu()
    monkeypatch.setattr(settings, "ALLOW_MOCK_PROVIDER", False)
    monkeypatch.setattr(settings, "AI_PROVIDER", "auto")
    monkeypatch.setattr(settings, "REMOTE_GPU_URL", "")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(settings, "DECART_API_KEY", "")

    name, model, is_free = get_active_provider_metadata()
    assert name == "free_vton"
    assert is_free is True
    assert isinstance(create_active_provider(), FreeVTONProvider)

    # With connected External GPU (e.g. Google Colab T4), RemoteGPUProvider takes priority
    set_runtime_remote_gpu("https://demo-colab.trycloudflare.com", "secret", "Tesla T4", "fashn-vton-1.5", 15.0)
    try:
        name, model, is_free = get_active_provider_metadata()
        assert name == "remote_gpu"
        assert model == "fashn-vton-1.5"
        assert is_free is True
        assert isinstance(create_active_provider(), RemoteGPUProvider)
    finally:
        clear_runtime_remote_gpu()

    # With optional GEMINI_API_KEY in auto mode, Gemini is selected (still free tier)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test_key")
    name, _, is_free = get_active_provider_metadata()
    assert name == "gemini"
    assert is_free is True
    assert isinstance(create_active_provider(), GeminiProvider)


def test_remote_gpu_url_validation_blocks_metadata():
    """Verify SSRF validation blocks cloud metadata URLs while permitting Colab Cloudflare tunnels."""
    assert validate_remote_gpu_url("https://abc-xyz.trycloudflare.com/") == "https://abc-xyz.trycloudflare.com"
    with pytest.raises(ValueError, match="Blocked"):
        validate_remote_gpu_url("http://169.254.169.254/latest/meta-data")
    with pytest.raises(ValueError, match="must start with http"):
        validate_remote_gpu_url("file:///etc/passwd")


@pytest.mark.asyncio
async def test_remote_gpu_provider_posts_tryon(monkeypatch):
    """Verify RemoteGPUProvider sends multipart images + X-Worker-Token cleanly."""
    import httpx

    provider = RemoteGPUProvider("https://abc.trycloudflare.com", token="tok_123")
    sample_out = _make_sample_jpeg((60, 80, 100), size=(768, 1024))

    class FakeResp:
        status_code = 200
        content = sample_out
        headers = {"X-Model-Name": "fashn-vton-1.5"}
        text = ""

    async def mock_post(self, url, headers=None, files=None, data=None, **kwargs):
        assert headers is not None
        assert data is not None
        if url.endswith("/tryon/async"):
            class NotFoundResp:
                status_code = 404
                content = b""
                headers = {}
                text = "Not Found"

            return NotFoundResp()
        assert url == "https://abc.trycloudflare.com/tryon"
        assert headers["X-Worker-Token"] == "tok_123"
        assert data["category"] == "jacket"
        assert data["garment_description"] == "Charcoal wool blazer"
        return FakeResp()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    res = await provider.generate_tryon(
        person_image=_make_sample_jpeg(),
        garment_image=_make_sample_jpeg(),
        prompt="Wear blazer",
        resolution="720p",
        category="jacket",
        garment_description="Charcoal wool blazer",
    )
    assert res.provider_name == "remote_gpu"
    assert res.model_name == "colab:fashn-vton-1.5"
    assert res.cost_usd == 0.0


@pytest.mark.asyncio
async def test_remote_gpu_provider_async_polling(monkeypatch):
    """Verify RemoteGPUProvider uses /tryon/async + /tryon/status/{job_id} polling to avoid 524 timeouts."""
    import httpx

    provider = RemoteGPUProvider("https://abc.trycloudflare.com", token="tok_123")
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
        headers = {"content-type": "image/jpeg", "X-Model-Name": "catvton-flux-4bit"}
        text = ""

    async def mock_post(self, url, headers=None, files=None, data=None, **kwargs):
        assert url == "https://abc.trycloudflare.com/tryon/async"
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
        prompt="Wear blazer",
        resolution="720p",
        category="jacket",
    )
    assert poll_calls == 2
    assert res.model_name == "colab:catvton-flux-4bit"


def test_is_remote_gpu_fallback_allowed() -> None:
    try:
        set_runtime_remote_gpu(
            "https://demo-colab.trycloudflare.com",
            "secret",
            "Tesla T4",
            "catvton-flux",
            15.0,
            strict_only=True,
        )
        assert is_remote_gpu_fallback_allowed() is False

        set_runtime_remote_gpu(
            "https://demo-colab.trycloudflare.com",
            "secret",
            "Tesla T4",
            "catvton-flux",
            15.0,
            strict_only=False,
        )
        assert is_remote_gpu_fallback_allowed() is True
    finally:
        clear_runtime_remote_gpu()


@pytest.mark.asyncio
async def test_remote_gpu_probe_rejects_webpage_and_non_json(monkeypatch):
    """Verify notebook webpage URLs, Tunnel prefixes, 530 HTML errors, and non-JSON responses produce clear messages."""
    import httpx
    from app.providers.remote_gpu import clean_worker_token, format_remote_gpu_error, probe_remote_gpu

    assert clean_worker_token("Worker Token :  tok_abc_123 \n") == "tok_abc_123"
    assert (
        validate_remote_gpu_url("Tunnel URL   : https://abc-xyz.trycloudflare.com/")
        == "https://abc-xyz.trycloudflare.com"
    )
    msg_530 = format_remote_gpu_error(530, "<!doctype html><html><body>Cloudflare error</body></html>", "text/html")
    assert "offline or disconnected (HTTP 530)" in msg_530
    msg_json = format_remote_gpu_error(500, '{"detail":"RuntimeError: OOM"}', "application/json")
    assert "RuntimeError: OOM" in msg_json

    with pytest.raises(ValueError, match="webpage URL"):
        validate_remote_gpu_url("https://colab.research.google.com/notebooks/antigravity_cli.ipynb")

    class HtmlResp:
        status_code = 200
        headers = {"content-type": "text/html; charset=utf-8"}

        def json(self):
            raise ValueError("Expecting value: line 1 column 1 (char 0)")

    async def mock_get(self, url, headers=None, **kwargs):
        assert headers is not None
        assert headers["X-Worker-Token"] == "tok"
        return HtmlResp()

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    with pytest.raises(RuntimeError, match="non-JSON"):
        await probe_remote_gpu("https://abc-xyz.trycloudflare.com", token="Worker Token : tok ")
