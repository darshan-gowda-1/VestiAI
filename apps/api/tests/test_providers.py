"""
Unit Tests for Virtual Try-On AI Providers
"""
import pytest
from app.providers.base import VirtualTryOnProvider, TryOnResult
from app.providers.mock import MockProvider
from app.providers.decart import DecartProvider, DECART_PRICING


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
