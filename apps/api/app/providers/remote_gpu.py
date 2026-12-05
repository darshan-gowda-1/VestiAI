"""
VestiAI AI Provider — External franciszzj/Leffa GPU Worker
Supports Kaggle / Google Colab Leffa worker endpoints (/health, /tryon/async, /tryon/status/{id}).
"""
import asyncio
import base64
import ipaddress
import json
import logging
import re
import time
from typing import Any, Optional
from urllib.parse import urlparse

import httpx

from app.providers.base import TryOnResult, VirtualTryOnProvider
from app.providers.image_utils import normalize_to_jpeg

logger = logging.getLogger("vestiai.providers.remote_gpu")

_PRIVATE_HOST_EXACT = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "169.254.169.254", "metadata.google.internal"}
_WEBPAGE_HOSTS = {"colab.research.google.com", "www.kaggle.com", "kaggle.com", "github.com", "huggingface.co"}
_TUNNEL_URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)


def clean_worker_token(token: str) -> str:
    """Strip whitespace and accidental 'Worker Token :' prefix copied from logs."""
    cleaned = (token or "").strip()
    if ":" in cleaned and cleaned.lower().startswith("worker token"):
        cleaned = cleaned.split(":", 1)[1].strip()
    return cleaned


def validate_remote_gpu_url(raw_url: str) -> str:
    """Normalize and validate an external Leffa GPU Worker URL against SSRF."""
    candidate = (raw_url or "").strip()
    if "://" in candidate and not candidate.lower().startswith("http"):
        m = _TUNNEL_URL_RE.search(candidate)
        if m:
            candidate = m.group(0)
    candidate = candidate.rstrip("/")
    parsed = urlparse(candidate)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise ValueError("Remote GPU URL must be a valid http(s):// Tunnel URL.")

    host = (parsed.hostname or "").lower()
    if host in _WEBPAGE_HOSTS:
        raise ValueError(
            f"You pasted the {host} webpage URL instead of the worker Tunnel URL. "
            "Paste the https://....trycloudflare.com URL printed by the Kaggle/Colab cell."
        )

    if host in _PRIVATE_HOST_EXACT or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError(f"Private/local host '{host}' is blocked for remote GPU connections.")

    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError(f"Private IP '{host}' is blocked for remote GPU connections.")
    except ValueError as exc:
        if "blocked" in str(exc):
            raise

    return f"{parsed.scheme}://{parsed.netloc}"


def _looks_like_html(body_text: str, content_type: str = "") -> bool:
    ct = (content_type or "").lower()
    head = (body_text or "").lstrip()[:200].lower()
    return "text/html" in ct or head.startswith("<!doctype html") or head.startswith("<html")


def _looks_like_dns_error(text: str) -> bool:
    lowered = (text or "").lower()
    return any(
        needle in lowered
        for needle in (
            "no such host",
            "getaddrinfo failed",
            "name or service not known",
            "temporary failure in name resolution",
            "nodename nor servname",
        )
    )


def format_remote_gpu_error(status_code: int, body_text: str, content_type: str = "") -> str:
    """Format actionable non-HTML error messages for Cloudflare/Leffa HTTP errors."""
    if _looks_like_dns_error(body_text):
        return (
            "Cloudflare Quick Tunnel URL could not be resolved (DNS no such host). "
            "The Kaggle/Colab Leffa worker cell likely stopped (this .trycloudflare.com URL expired), "
            "or a brand-new tunnel is still propagating DNS. Wait 5-10s and retry, or re-run the "
            "Kaggle/Colab Leffa cell and paste the new Tunnel URL & Worker Token."
        )
    if status_code == 530:
        return (
            "Cloudflare Tunnel returned HTTP 530 (the Kaggle/Colab cell stopped or restarted). "
            "Re-run the Leffa cell and paste the new Tunnel URL & Worker Token."
        )
    if status_code == 524:
        return "Cloudflare Tunnel timed out (HTTP 524). Re-try or enable Reference Acceleration."
    if status_code == 401:
        return "Worker Token rejected (HTTP 401). Verify X-Worker-Token matches the cell output."
    if _looks_like_html(body_text, content_type):
        return f"External GPU worker returned an HTML error page (HTTP {status_code}). Verify the worker is still running."
    compact = re.sub(r"\s+", " ", (body_text or "")).strip()[:220]
    return f"Leffa worker error ({status_code}): {compact or 'Unknown error'}"


async def probe_remote_gpu(base_url: str, token: str = "") -> dict[str, Any]:
    """Probe the remote Kaggle/Colab franciszzj/Leffa GPU Worker /health endpoint."""
    safe_url = validate_remote_gpu_url(base_url)
    clean_token = clean_worker_token(token)
    headers: dict[str, str] = {"X-Worker-Token": clean_token} if clean_token else {}

    res: Optional[httpx.Response] = None
    last_exc: Optional[Exception] = None
    max_attempts = 5
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=False) as client:
        for attempt in range(max_attempts):
            try:
                res = await client.get(f"{safe_url}/health", headers=headers)
                if res.status_code in (502, 503, 504, 530) and attempt < max_attempts - 1:
                    await asyncio.sleep(2.5)
                    continue
                last_exc = None
                break
            except httpx.RequestError as exc:
                last_exc = exc
                if attempt < max_attempts - 1:
                    await asyncio.sleep(2.5)
                    continue
        if last_exc is not None or res is None:
            if _looks_like_dns_error(str(last_exc)):
                raise RuntimeError(format_remote_gpu_error(502, str(last_exc))) from last_exc
            raise RuntimeError(f"Unable to reach Leffa GPU worker at {safe_url}: {last_exc}") from last_exc

    if res.status_code == 200:
        try:
            data = res.json()
        except ValueError as exc:
            content_type = res.headers.get("content-type", "unknown")
            raise RuntimeError(
                f"Target /health returned non-JSON ({content_type}). "
                "Verify your https://....trycloudflare.com Tunnel URL and that the Leffa worker cell is running."
            ) from exc
        if isinstance(data, dict) and data.get("service") == "vestiai-leffa-worker":
            return data
        raise RuntimeError(
            "Connected URL returned an unrecognized /health payload. Launch infra/leffa/kaggle_leffa_cell.py and connect its Tunnel URL."
        )

    raise RuntimeError(
        format_remote_gpu_error(
            res.status_code,
            getattr(res, "text", ""),
            res.headers.get("content-type", ""),
        )
    )


class RemoteGPUProvider(VirtualTryOnProvider):
    """Executes virtual try-on remotely via franciszzj/Leffa Kaggle/Colab GPU worker."""

    def __init__(
        self,
        base_url: str,
        token: str = "",
        model_label: str = "franciszzj-leffa",
    ):
        self.base_url = validate_remote_gpu_url(base_url)
        self.token = clean_worker_token(token)
        self.model_label = model_label

    async def generate_tryon(
        self,
        person_image: bytes,
        garment_image: bytes,
        prompt: str,
        resolution: str = "720p",
        category: str = "jacket",
        garment_description: Optional[str] = None,
        mask_image: Optional[bytes] = None,
        leffa_model_type: str = "auto",
        ref_acceleration: bool = False,
        repaint: bool = False,
        preprocess_garment: bool = False,
        steps: int = 35,
        scale: float = 2.5,
        seed: int = 42,
    ) -> TryOnResult:
        start_time = time.monotonic()
        headers: dict[str, str] = {"X-Worker-Token": self.token} if self.token else {}
        files: dict[str, tuple[str, bytes, str]] = {
            "person_image": ("person.jpg", person_image, "image/jpeg"),
            "garment_image": ("garment.jpg", garment_image, "image/jpeg"),
        }
        if mask_image:
            files["mask_image"] = ("mask.png", mask_image, "image/png")

        form_data = {
            "category": category,
            "resolution": resolution,
            "leffa_model_type": leffa_model_type,
            "ref_acceleration": "true" if ref_acceleration else "false",
            "repaint": "true" if repaint else "false",
            "preprocess_garment": "true" if preprocess_garment else "false",
            "steps": str(steps),
            "scale": str(scale),
            "seed": str(seed),
        }

        async with httpx.AsyncClient(timeout=180.0, follow_redirects=False) as client:
            start_res = await client.post(
                f"{self.base_url}/tryon/async",
                headers=headers,
                files=files,
                data=form_data,
            )

            if start_res.status_code == 404:
                sync_res = await client.post(
                    f"{self.base_url}/tryon",
                    headers=headers,
                    files=files,
                    data=form_data,
                )
                if sync_res.status_code >= 400:
                    raise RuntimeError(
                        format_remote_gpu_error(
                            sync_res.status_code,
                            getattr(sync_res, "text", ""),
                            sync_res.headers.get("content-type", ""),
                        )
                    )
                final_res = sync_res
            elif start_res.status_code >= 400:
                raise RuntimeError(
                    format_remote_gpu_error(
                        start_res.status_code,
                        getattr(start_res, "text", ""),
                        start_res.headers.get("content-type", ""),
                    )
                )
            else:
                job_id = start_res.json()["job_id"]
                deadline = time.monotonic() + 720.0
                final_res = None
                while time.monotonic() < deadline:
                    await asyncio.sleep(2.0)
                    poll_res = await client.get(
                        f"{self.base_url}/tryon/status/{job_id}",
                        headers=headers,
                    )
                    if poll_res.status_code >= 400:
                        raise RuntimeError(
                            format_remote_gpu_error(
                                poll_res.status_code,
                                getattr(poll_res, "text", ""),
                                poll_res.headers.get("content-type", ""),
                            )
                        )
                    ct = poll_res.headers.get("content-type", "").lower()
                    if "image/" in ct:
                        final_res = poll_res
                        break
                    payload = poll_res.json()
                    if payload.get("status") == "failed":
                        raise RuntimeError(payload.get("detail") or "Leffa generation failed")
                if final_res is None:
                    raise RuntimeError("Leffa worker polling timed out after 720s.")

        elapsed_ms = int((time.monotonic() - start_time) * 1000)
        jpeg_bytes = normalize_to_jpeg(final_res.content)
        model_header = final_res.headers.get("X-Model-Name") or self.model_label

        variant_header = final_res.headers.get("X-Leffa-Variant")
        if not variant_header:
            cat_l = (category or "jacket").lower()
            variant_header = (
                leffa_model_type
                if leffa_model_type in ("viton_hd", "dress_code")
                else ("dress_code" if cat_l in ("dress", "trousers", "skirt") else "viton_hd")
            )

        breakdown: dict[str, float] | None = None
        raw_timing = final_res.headers.get("X-Inference-Breakdown")
        if raw_timing:
            try:
                parsed_t = json.loads(raw_timing)
                if isinstance(parsed_t, dict):
                    breakdown = {str(k): float(v) for k, v in parsed_t.items()}
            except (ValueError, TypeError):
                breakdown = None

        densepose_bytes: Optional[bytes] = None
        mask_bytes_out: Optional[bytes] = None
        dp_b64 = final_res.headers.get("X-DensePose-B64")
        mask_b64 = final_res.headers.get("X-Mask-B64")
        if dp_b64:
            try:
                densepose_bytes = base64.b64decode(dp_b64)
            except Exception:
                densepose_bytes = None
        if mask_b64:
            try:
                mask_bytes_out = base64.b64decode(mask_b64)
            except Exception:
                mask_bytes_out = None

        return TryOnResult(
            image_data=jpeg_bytes,
            provider_name=self.get_provider_name(),
            model_name=model_header,
            resolution=resolution,
            generation_time_ms=elapsed_ms,
            cost_usd=0.0,
            densepose_image=densepose_bytes,
            mask_image=mask_bytes_out,
            leffa_model_variant=variant_header,
            inference_breakdown=breakdown,
        )

    async def animate_image(
        self,
        image_bytes: bytes,
        motion_style: str = "runway",
        num_frames: int = 14,
        fps: int = 7,
        motion_bucket_id: int = 96,
    ) -> Optional[tuple[bytes, str, int]]:
        """
        Call optional GPU Image-to-Video endpoint (/animate) on the Kaggle/Colab worker.
        Returns (video_bytes, provider_label, elapsed_ms) or None if SVD-XT is not loaded/supported.
        """
        start_time = time.monotonic()
        headers: dict[str, str] = {"X-Worker-Token": self.token} if self.token else {}
        files = {"image": ("tryon_result.jpg", image_bytes, "image/jpeg")}
        data = {
            "motion_style": motion_style,
            "num_frames": str(num_frames),
            "fps": str(fps),
            "motion_bucket_id": str(motion_bucket_id),
        }
        try:
            async with httpx.AsyncClient(timeout=360.0, follow_redirects=False) as client:
                res = await client.post(
                    f"{self.base_url}/animate",
                    headers=headers,
                    files=files,
                    data=data,
                )
            if res.status_code in (404, 501):
                return None
            if res.status_code >= 400:
                logger.warning("Remote /animate failed (%s): %s", res.status_code, getattr(res, "text", "")[:180])
                return None
            ct = res.headers.get("content-type", "").lower()
            if "video/" not in ct or len(res.content) < 512:
                return None
            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            provider_lbl = res.headers.get("X-Video-Model") or "svd-xt-fp16"
            return res.content, provider_lbl, elapsed_ms
        except Exception as exc:
            logger.warning("Remote /animate unavailable (%s); falling back to client motion", exc)
            return None

    def get_provider_name(self) -> str:
        return "leffa_remote"

    def get_cost_per_generation(self, resolution: str) -> float:
        return 0.0


LeffaRemoteProvider = RemoteGPUProvider
