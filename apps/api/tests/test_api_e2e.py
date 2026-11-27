"""
End-to-End API Integration Tests for VestiAI
Tests auth, uploads, catalogue, try-on lifecycle, and ownership isolation.
"""
from io import BytesIO
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import settings
from app.main import app


def _make_test_image(color=(120, 90, 70), size=(256, 256)) -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture(autouse=True)
def enable_mock_for_tests(monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_MOCK_PROVIDER", True)
    monkeypatch.setattr(settings, "DECART_API_KEY", "")


def test_full_tryon_pipeline_and_ownership(monkeypatch):
    with TestClient(app) as client:
        # 1. System status & seeded catalogue
        status_res = client.get("/api/v1/system/status")
        assert status_res.status_code == 200
        status_json = status_res.json()
        assert status_json["provider_ready"] is True
        assert status_json["is_free_tier"] is True

        prod_res = client.get("/api/v1/products")
        assert prod_res.status_code == 200
        products = prod_res.json()
        assert len(products) >= 5

        # 2. Register & login user A
        reg_res = client.post(
            "/api/v1/auth/register",
            json={
                "name": "Elena Vance",
                "email": "elena@example.com",
                "password": "StrongPassword123!",
            },
        )
        assert reg_res.status_code in (201, 400)

        login_res = client.post(
            "/api/v1/auth/login",
            json={"email": "elena@example.com", "password": "StrongPassword123!"},
        )
        assert login_res.status_code == 200
        token_a = login_res.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}

        me_res = client.get("/api/v1/users/me", headers=headers_a)
        assert me_res.status_code == 200
        assert me_res.json()["email"] == "elena@example.com"

        # 3. Upload person & garment images (verify image/jpg normalization too)
        p_up = client.post(
            "/api/v1/uploads/person",
            headers=headers_a,
            files={"file": ("person.jpg", _make_test_image((200, 180, 160)), "image/jpg")},
        )
        assert p_up.status_code == 201
        person_id = p_up.json()["id"]

        g_up = client.post(
            "/api/v1/uploads/garment",
            headers=headers_a,
            files={"file": ("garment.jpg", _make_test_image((40, 50, 60)), "image/jpeg")},
        )
        assert g_up.status_code == 201
        garment_id = g_up.json()["id"]

        # 4. Create try-on job (TestClient runs BackgroundTasks synchronously)
        tryon_res = client.post(
            "/api/v1/tryons",
            headers=headers_a,
            json={
                "person_image_id": person_id,
                "garment_image_id": garment_id,
                "category": "jacket",
                "resolution": "720p",
            },
        )
        assert tryon_res.status_code == 201
        job_id = tryon_res.json()["id"]

        # 5. Fetch completed job & result URL
        job_detail = client.get(f"/api/v1/tryons/{job_id}", headers=headers_a)
        assert job_detail.status_code == 200
        data = job_detail.json()
        assert data["status"] == "completed"
        assert data["result"] is not None
        assert data["result"]["result_url"] is not None

        # 6. Verify ownership isolation via a guest user B
        guest_res = client.post("/api/v1/auth/guest")
        assert guest_res.status_code == 200
        headers_b = {"Authorization": f"Bearer {guest_res.json()['access_token']}"}

        forbidden_get = client.get(f"/api/v1/tryons/{job_id}", headers=headers_b)
        assert forbidden_get.status_code == 404

        # 7. Test runtime External GPU (Colab) connect & disconnect endpoints cleanly
        async def mock_probe(url, token=""):
            return {"status": "healthy", "service": "vestiai-gpu-worker", "model": "fashn-vton-1.5", "gpu_name": "Tesla T4", "vram_gb": 15.0}

        monkeypatch.setattr("app.api.v1.endpoints.system.probe_remote_gpu", mock_probe)
        conn_res = client.post(
            "/api/v1/system/remote-gpu",
            headers=headers_a,
            json={"url": "https://test-gpu.trycloudflare.com", "token": "tok", "strict_only": True},
        )
        assert conn_res.status_code == 200
        assert conn_res.json()["remote_gpu_configured"] is True
        assert conn_res.json()["remote_gpu_name"] == "Tesla T4"
        assert conn_res.json()["remote_gpu_strict"] is True

        disc_res = client.delete("/api/v1/system/remote-gpu", headers=headers_a)
        assert disc_res.status_code == 200
        assert disc_res.json()["remote_gpu_configured"] is False

        # 8. Clean up job
        del_res = client.delete(f"/api/v1/tryons/{job_id}", headers=headers_a)
        assert del_res.status_code == 204


def test_realtime_token_requires_decart_key():
    with TestClient(app) as client:
        res = client.post("/api/v1/realtime/token")
        assert res.status_code == 503
        assert "DECART_API_KEY" in res.json()["detail"]


def test_realtime_token_forwards_openapi_payload_and_maps_errors(monkeypatch):
    import httpx

    monkeypatch.setattr(settings, "DECART_API_KEY", "dct_test_master_key")
    captured = {}

    class MockResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
            self.text = str(payload)

        def json(self):
            return self._payload

    async def mock_post(self, url, headers=None, json=None, **kwargs):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        return MockResponse(
            200,
            {
                "apiKey": "ek_ephemeral_token_123",
                "expiresAt": "2026-11-25T20:25:00Z",
                "permissions": {"models": ["lucy-2.6"], "origins": ["http://localhost:3000"]},
                "constraints": {"realtime": {"maxSessionDuration": 300}},
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/realtime/token",
            headers={"Origin": "http://localhost:3000"},
            json={
                "expiresIn": 300,
                "allowedModels": ["lucy-2.6"],
                "constraints": {"realtime": {"maxSessionDuration": 300}},
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["apiKey"] == "ek_ephemeral_token_123"
        assert data["expiresAt"] == "2026-11-25T20:25:00Z"
        assert data["permissions"]["models"] == ["lucy-2.6"]
        assert data["constraints"]["realtime"]["maxSessionDuration"] == 300
        assert captured["headers"]["x-api-key"] == "dct_test_master_key"
        assert captured["json"]["allowedOrigins"] == ["http://localhost:3000"]

        # Verify 403 mapping (client token cannot mint client token)
        async def mock_403(self, *args, **kwargs):
            return MockResponse(403, {"detail": "Cannot create client token from a client token"})

        monkeypatch.setattr(httpx.AsyncClient, "post", mock_403)
        res_403 = client.post("/api/v1/realtime/token")
        assert res_403.status_code == 403


def test_realtime_token_handles_non_json_422(monkeypatch):
    import httpx

    monkeypatch.setattr(settings, "DECART_API_KEY", "dct_test_master_key")

    class Html422:
        status_code = 422
        text = "<html>Validation Failed</html>"

        def json(self):
            raise ValueError("Expecting value")

    async def mock_post(self, *args, **kwargs):
        return Html422()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    with TestClient(app) as client:
        res = client.post("/api/v1/realtime/token")
        assert res.status_code == 422
        assert "Validation Failed" in res.json()["detail"]
