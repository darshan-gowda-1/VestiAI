"""
End-to-End API Integration Tests for VestiAI (franciszzj/Leffa Architecture)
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

        # 4. Create try-on job with franciszzj/Leffa parameters
        tryon_res = client.post(
            "/api/v1/tryons",
            headers=headers_a,
            json={
                "person_image_id": person_id,
                "garment_image_id": garment_id,
                "mask_image_id": mask_id,
                "category": "jacket",
                "resolution": "720p",
                "leffa_model_type": "viton_hd",
                "ref_acceleration": True,
                "repaint": False,
                "preprocess_garment": False,
                "steps": 35,
                "scale": 2.5,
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

        # 7. Test runtime Leffa GPU connect & disconnect endpoints cleanly
        async def mock_probe(url, token=""):
            return {
                "status": "healthy",
                "service": "vestiai-leffa-worker",
                "model": "franciszzj-leffa",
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

        disc_res = client.delete("/api/v1/system/remote-gpu", headers=headers_a)
        assert disc_res.status_code == 200
        assert disc_res.json()["remote_gpu_configured"] is False

        # 8. Legacy realtime endpoint is cleanly removed
        assert client.post("/api/v1/realtime/token").status_code == 404

        # 9. Clean up job
        del_res = client.delete(f"/api/v1/tryons/{job_id}", headers=headers_a)
        assert del_res.status_code == 204


def test_ecommerce_video_explainability_and_analytics_e2e():
    """Verify full storefront (catalogue, reviews, wishlist, cart, checkout), explainability, /animate, and /analytics."""
    with TestClient(app) as client:
        guest = client.post("/api/v1/auth/guest")
        assert guest.status_code == 200
        headers = {"Authorization": f"Bearer {guest.json()['access_token']}"}

        # 1. Enriched 6-category catalogue + strict Men / Women separation
        prods_res = client.get("/api/v1/products?sort=price_desc")
        assert prods_res.status_code == 200
        prods = prods_res.json()
        assert len(prods) >= 12
        men_prods = client.get("/api/v1/products?gender=men").json()
        women_prods = client.get("/api/v1/products?gender=women").json()
        assert len(men_prods) >= 5
        assert len(women_prods) >= 5
        assert all(p["gender"] == "men" for p in men_prods)
        assert all(p["gender"] == "women" for p in women_prods)
        first = prods[0]
        assert len(first["sizes"]) >= 3
        assert len(first["colors"]) >= 1

        # 2. Product detail + size chart + review submission
        detail_res = client.get(f"/api/v1/products/{first['id']}")
        assert detail_res.status_code == 200
        detail_json = detail_res.json()
        assert len(detail_json["size_chart"]) >= 3
        initial_stock = detail_json["stock_count"]
        rev_res = client.post(
            f"/api/v1/products/{first['id']}/reviews",
            headers=headers,
            json={"rating": 5, "fit_feedback": "True to Size", "comment": "Impressive drape and fabric."},
        )
        assert rev_res.status_code == 201

        # 3. Wishlist toggle
        wish_res = client.post("/api/v1/wishlist/toggle", headers=headers, json={"product_id": first["id"]})
        assert wish_res.status_code == 200
        assert wish_res.json()["in_wishlist"] is True
        assert len(client.get("/api/v1/wishlist", headers=headers).json()) >= 1

        # 4. Run Try-On -> verify explainability artifacts + SSIM/PSNR + /animate fallback
        p_up = client.post(
            "/api/v1/uploads/person",
            headers=headers,
            files={"file": ("model.jpg", _make_test_image((150, 120, 100)), "image/jpeg")},
        )
        assert p_up.status_code == 201
        job_res = client.post(
            "/api/v1/tryons",
            headers=headers,
            json={
                "person_image_id": p_up.json()["id"],
                "product_id": first["id"],
                "category": first["category_slug"] or "jacket",
                "resolution": "720p",
            },
        )
        assert job_res.status_code == 201
        job_id = job_res.json()["id"]

        done_job = None
        for _ in range(25):
            r = client.get(f"/api/v1/tryons/{job_id}", headers=headers)
            if r.json()["status"] == "completed":
                done_job = r.json()
                break
        assert done_job is not None
        assert done_job["result"]["mask_url"] is not None
        assert done_job["result"]["densepose_url"] is not None
        assert done_job["result"]["background_ssim"] is not None
        assert done_job["result"]["background_psnr"] is not None

        anim_res = client.post(f"/api/v1/tryons/{job_id}/animate", headers=headers, json={"motion_style": "runway"})
        assert anim_res.status_code == 200
        assert anim_res.json()["mode"] in ("gpu_video", "browser_3d_motion")

        # 5. Add fitted item to bag -> promo checkout -> order history
        cart_res = client.post(
            "/api/v1/cart",
            headers=headers,
            json={
                "product_id": first["id"],
                "size": "M",
                "color_name": first["colors"][0]["name"],
                "quantity": 1,
                "tryon_job_id": job_id,
            },
        )
        assert cart_res.status_code == 201
        assert cart_res.json()["item_count"] >= 1

        order_res = client.post(
            "/api/v1/orders",
            headers=headers,
            json={
                "shipping_name": "Prof Evaluator",
                "shipping_email": "prof@university.edu",
                "shipping_address": "100 Campus Way",
                "shipping_city": "Boston",
                "shipping_country": "United States",
                "promo_code": "ATELIER20",
                "payment_last4": "4242",
            },
        )
        assert order_res.status_code == 201
        order_json = order_res.json()
        assert order_json["discount_usd"] > 0
        assert order_json["tax_usd"] > 0
        assert order_json["status"] == "simulated_confirmed"

        # Stock was deducted cleanly; cancelling restores inventory
        post_order_stock = client.get(f"/api/v1/products/{first['id']}").json()["stock_count"]
        assert post_order_stock == initial_stock - 1
        cancel_order_res = client.post(f"/api/v1/orders/{order_json['id']}/cancel", headers=headers)
        assert cancel_order_res.status_code == 200
        assert cancel_order_res.json()["status"] == "cancelled"
        restored_stock = client.get(f"/api/v1/products/{first['id']}").json()["stock_count"]
        assert restored_stock == initial_stock

        # Guest cart/wishlist merge + Analytics telemetry verification
        reg_user = client.post(
            "/api/v1/auth/register",
            json={"name": "Merge Buyer", "email": "merge_buyer@example.com", "password": "StrongPassword123!"},
        )
        assert reg_user.status_code in (201, 400)
        login_res = client.post(
            "/api/v1/auth/login",
            json={"email": "merge_buyer@example.com", "password": "StrongPassword123!"},
        )
        auth_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
        merge_res = client.post(
            "/api/v1/commerce/merge-guest",
            headers=auth_headers,
            json={"guest_token": guest.json()["access_token"]},
        )
        assert merge_res.status_code == 200
        assert merge_res.json()["merged_wishlist_items"] >= 0

        # Job cancellation check & Analytics telemetry
        cancel_job_res = client.post(f"/api/v1/tryons/{job_id}/cancel", headers=headers)
        assert cancel_job_res.status_code == 200

        ana_res = client.get("/api/v1/analytics/overview")
        assert ana_res.status_code == 200
        ana = ana_res.json()
        assert ana["total_jobs"] >= 1
        assert ana["tryon_to_cart_rate"] >= 0
        assert "evaluation_scope_note" in ana
