"""
End-to-End API Integration Tests for VestiAI (ComfyUI_CatVTON_Wrapper Architecture)
Tests auth, person/garment/mask uploads, catalogue, try-on lifecycle, remote GPU bridge, and ownership isolation.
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


def test_full_tryon_pipeline_with_mask_and_ownership(monkeypatch):
    with TestClient(app) as client:
        # 1. System status & seeded catalogue
        status_res = client.get("/api/v1/system/status")
        assert status_res.status_code == 200
        status_json = status_res.json()
        assert status_json["provider_ready"] is True
        assert status_json["is_free_tier"] is True
        assert "decart_configured" not in status_json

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

        # 3. Upload person, garment, and optional mask images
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

        m_up = client.post(
            "/api/v1/uploads/mask",
            headers=headers_a,
            files={"file": ("mask.png", _make_test_image((255, 255, 255)), "image/png")},
        )
        assert m_up.status_code == 201
        assert m_up.json()["content_type"] == "image/png"
        mask_id = m_up.json()["id"]

        # 4. Create try-on job with ComfyUI_CatVTON_Wrapper parameters
        tryon_res = client.post(
            "/api/v1/tryons",
            headers=headers_a,
            json={
                "person_image_id": person_id,
                "garment_image_id": garment_id,
                "mask_image_id": mask_id,
                "category": "jacket",
                "resolution": "720p",
                "mask_grow": 25,
                "steps": 40,
                "cfg": 2.5,
                "mixed_precision": "fp16",
                "seed": 42,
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

        # 7. Test runtime CatVTON GPU connect & disconnect endpoints cleanly
        async def mock_probe(url, token=""):
            return {
                "status": "healthy",
                "service": "vestiai-catvton-worker",
                "model": "comfyui-catvton-wrapper",
                "mode": "direct",
                "gpu_name": "Tesla T4",
                "vram_gb": 15.0,
            }

        monkeypatch.setattr("app.api.v1.endpoints.system.probe_remote_gpu", mock_probe)
        conn_res = client.post(
            "/api/v1/system/remote-gpu",
            headers=headers_a,
            json={"url": "https://test-gpu.trycloudflare.com", "token": "tok"},
        )
        assert conn_res.status_code == 200
        assert conn_res.json()["remote_gpu_configured"] is True
        assert conn_res.json()["remote_gpu_name"] == "Tesla T4"
        assert conn_res.json()["remote_gpu_mode"] == "direct"

        disc_res = client.delete("/api/v1/system/remote-gpu", headers=headers_a)
        assert disc_res.status_code == 200
        assert disc_res.json()["remote_gpu_configured"] is False

        # 8. Legacy realtime endpoint is cleanly removed
        assert client.post("/api/v1/realtime/token").status_code == 404

        # 9. Clean up job
        del_res = client.delete(f"/api/v1/tryons/{job_id}", headers=headers_a)
        assert del_res.status_code == 204
