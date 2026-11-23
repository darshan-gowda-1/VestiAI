"""
VestiAI Backend - Basic Tests
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app


client = TestClient(app)


def test_root_health():
    """Test root health endpoint returns 200."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app"] == "VestiAI"


def test_api_v1_health():
    """Test API v1 health endpoint returns 200."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["api_version"] == "v1"


def test_nonexistent_route():
    """Test that a nonexistent route returns 404."""
    response = client.get("/api/v1/nonexistent")
    assert response.status_code == 404
