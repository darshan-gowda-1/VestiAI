"""
Unit Tests for VestiAI Prompt Service
"""
import pytest
from app.services.prompt_service import (
    BASE_PROMPT,
    CATEGORY_PROMPTS,
    PROMPT_VERSION,
    build_prompt,
    get_available_categories,
)


def test_base_prompt_contains_identity_preservation():
    """Ensure base prompt explicitly enforces face and identity preservation."""
    assert "Preserve the person's identity" in BASE_PROMPT
    assert "face, hairstyle, skin tone" in BASE_PROMPT
    assert "Do not change the person's age, facial features or body shape" in BASE_PROMPT


def test_all_categories_supported():
    """Verify all 6 required categories are supported."""
    cats = get_available_categories()
    expected = ["tshirt", "shirt", "jacket", "dress", "trousers", "skirt"]
    for exp in expected:
        assert exp in cats


def test_build_prompt_with_category():
    """Test prompt building includes base + category instructions."""
    prompt = build_prompt("jacket")
    assert BASE_PROMPT in prompt
    assert CATEGORY_PROMPTS["jacket"] in prompt


def test_build_prompt_with_product_description():
    """Test prompt building appends sanitized product description."""
    desc = "Vintage distressed brown leather jacket with brass zippers"
    prompt = build_prompt("jacket", product_description=desc)
    assert desc in prompt
    assert "The garment is described as:" in prompt


def test_build_prompt_sanitizes_long_description():
    """Test prompt truncates excessively long product descriptions."""
    long_desc = "a" * 1000
    prompt = build_prompt("shirt", product_description=long_desc)
    # Should not include all 1000 characters
    assert len(prompt) < len(BASE_PROMPT) + len(CATEGORY_PROMPTS["shirt"]) + 600
