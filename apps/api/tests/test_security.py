"""
Unit Tests for VestiAI Authentication & Security
"""
from datetime import timedelta
import pytest
from app.core.security import (
    create_access_token,
    decode_token,
    get_password_hash,
    verify_password,
)


def test_password_hashing():
    """Verify bcrypt hash generation and verification."""
    password = "SuperSecretPassword123!"
    hashed = get_password_hash(password)
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_token_creation_and_decoding():
    """Verify access token creation, subject encoding, and decoding."""
    user_id = "123e4567-e89b-12d3-a456-426614174000"
    token = create_access_token(subject=user_id)
    assert isinstance(token, str)
    assert len(token) > 20

    payload = decode_token(token)
    assert payload is not None
    assert payload["sub"] == user_id
    assert payload["type"] == "access"


def test_invalid_jwt_token_returns_none():
    """Verify decoding a malformed or invalid token returns None."""
    assert decode_token("invalid.token.structure") is None
    assert decode_token("") is None
