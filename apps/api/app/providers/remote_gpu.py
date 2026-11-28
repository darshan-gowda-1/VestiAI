"""
VestiAI AI Provider - External GPU Worker Bridge (Google Colab / Kaggle / RunPod / Cloud GPU)
Connects VestiAI to an external CUDA server running gpu_worker_server.py (e.g. FASHN VTON v1.5)
exposed via Cloudflare Tunnel, ngrok, or private LAN/cloud HTTPS URL.
"""
import asyncio
import ipaddress
import json
import logging
import re
import time
from typing import Any, Optional
from urllib.parse import urlparse

import httpx

from app.providers.base import TryOnResult, VirtualTryOnProvider
from app.providers.image_utils import normalize_to_jpeg, validate_and_format_output

logger = logging.getLogger("vestiai.providers.remote_gpu")


NOTEBOOK_WEBPAGE_HOSTS = frozenset(
    {
        "colab.research.google.com",
        "kaggle.com",
        "www.kaggle.com",
        "github.com",
        "www.github.com",
        "huggingface.co",
        "www.huggingface.co",
    }
)


def clean_worker_token(raw_token: str) -> str:
    """Normalize pasted worker tokens (strip whitespace and optional 'Worker Token :' label)."""
    cleaned = (raw_token or "").strip()
    cleaned = re.sub(r"^(?:x-worker-token|worker\s*token|token)\s*:\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def validate_remote_gpu_url(raw_url: str) -> str:
    """
    Validate and normalize an external GPU worker base URL.
    Blocks non-HTTP(S) schemes, cloud metadata endpoints, and raw notebook webpage URLs.
    """
    cleaned = (raw_url or "").strip()
    cleaned = re.sub(r"^(?:tunnel\s*url|worker\s*url|url)\s*:\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.strip().rstrip("/")
    if not cleaned:
        raise ValueError("Remote GPU URL cannot be empty")

    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Remote GPU URL must start with http:// or https://")

    hostname = (parsed.hostname or "").lower()
    if hostname in ("metadata.google.internal", "metadata"):
        raise ValueError("Blocked cloud metadata hostname")
    if hostname in NOTEBOOK_WEBPAGE_HOSTS:
        raise ValueError(
            f"'{hostname}' is a webpage URL, not a running GPU worker tunnel. "
            "Upload the notebook to Colab, click Run all, and paste the https://....trycloudflare.com Tunnel URL printed in Colab output."
        )

    try:
        ip = ipaddress.ip_address(hostname)
        if ip.is_link_local:
            raise ValueError("Blocked link-local metadata IP range")
    except ValueError as exc:
        if "Blocked" in str(exc):
            raise

    return cleaned


def _looks_like_html(body_text: str, content_type: str = "") -> bool:
    ct = (content_type or "").lower()
    lower = (body_text or "").lstrip()[:256].lower()
    return "text/html" in ct or lower.startswith("<!doctype") or lower.startswith("<html")


def format_remote_gpu_error(status_code: int, body_text: str, content_type: str = "") -> str:
    """Turn raw HTTP/Cloudflare tunnel errors into clear actionable messages."""
    if status_code == 401:
        return (
            "External GPU worker rejected X-Worker-Token (401 Unauthorized). "
            "Copy BOTH the Tunnel URL and Worker Token from the same active Colab run."
        )
    if status_code == 524:
        return (
            "External GPU worker timed out behind Cloudflare (>100s, HTTP 524). "
            "Recopy the latest Colab worker cell (which uses async polling) and reconnect in Studio."
        )
    if status_code == 530 or (status_code in (502, 504) and _looks_like_html(body_text, content_type)):
        return (
            f"External GPU tunnel is offline or disconnected (HTTP {status_code}). "
            "Re-run the Colab worker cell and reconnect the new Tunnel URL & Worker Token in Studio."
        )
    try:
        payload = json.loads(body_text)
        if isinstance(payload, dict) and payload.get("detail"):
            return f"External GPU worker error ({status_code}): {str(payload['detail'])[:260]}"
    except ValueError:
        pass
    if _looks_like_html(body_text, content_type):
        return f"External GPU worker returned an HTML error page (HTTP {status_code}). Verify Colab is still running."
    compact = re.sub(r"\s+", " ", (body_text or "")).strip()[:220]
    return f"External GPU worker error ({status_code}): {compact or 'Unknown error'}"


async def probe_remote_gpu(base_url: str, token: str = "") -> dict[str, Any]:
    """Verify the external GPU worker responds cleanly to /health (retrying brief tunnel DNS warmup)."""
    safe_url = validate_remote_gpu_url(base_url)
    clean_token = clean_worker_token(token)
    headers = {"X-Worker-Token": clean_token} if clean_token else {}

    res: Optional[httpx.Response] = None
    last_exc: Optional[Exception] = None
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=False) as client:
        for attempt in range(3):
            try:
                res = await client.get(f"{safe_url}/health", headers=headers)
                if res.status_code in (502, 503, 504, 530) and attempt < 2:
                    await asyncio.sleep(2.0)
                    continue
                last_exc = None
                break
            except httpx.RequestError as exc:
                last_exc = exc
                if attempt < 2:
                    await asyncio.sleep(2.0)
                    continue
        if last_exc is not None or res is None:
            raise RuntimeError(f"Unable to reach GPU worker at {safe_url}: {last_exc}") from last_exc

    if res.status_code != 200:
        raise RuntimeError(
            format_remote_gpu_error(
                res.status_code,
                getattr(res, "text", ""),
                res.headers.get("content-type", ""),
            )
        )

    try:
        data = res.json()
    except ValueError as exc:
        content_type = res.headers.get("content-type", "unknown")
        raise RuntimeError(
            f"External GPU /health returned non-JSON ({content_type}). "
            "Make sure you pasted the latest https://....trycloudflare.com Tunnel URL and that the Colab cell is still running."
        ) from exc

    if not isinstance(data, dict) or data.get("service") != "vestiai-gpu-worker":
        raise RuntimeError("Target URL did not identify as a VestiAI GPU worker")
    return data


class RemoteGPUProvider(VirtualTryOnProvider):
    """Virtual try-on provider delegating inference to a user-connected external CUDA GPU."""

    def __init__(
        self,
        base_url: str,
        token: str = "",
        model_label: str = "fashn-vton-1.5",
        timeout_seconds: float = 720.0,
    ):
        self.base_url = validate_remote_gpu_url(base_url)
        self.token = clean_worker_token(token)
        self.model_label = model_label
        self.timeout_seconds = timeout_seconds

    async def generate_tryon(
        self,
        person_image: bytes,
        garment_image: bytes,
        prompt: str,
        resolution: str = "720p",
        category: str = "jacket",
        garment_description: Optional[str] = None,
    ) -> TryOnResult:
        if resolution not in ("480p", "720p"):
            raise ValueError(f"Unsupported resolution: {resolution}. Use 480p or 720p.")

        person_jpeg = normalize_to_jpeg(person_image, max_dim=1536)
        garment_jpeg = normalize_to_jpeg(garment_image, max_dim=1536)

        headers = {"X-Worker-Token": self.token} if self.token else {}
        files = {
            "person_image": ("person.jpg", person_jpeg, "image/jpeg"),
            "garment_image": ("garment.jpg", garment_jpeg, "image/jpeg"),
        }
        form_data = {
            "category": category,
            "resolution": resolution,
            "garment_photo_type": "flat-lay",
            "garment_description": (garment_description or f"{category} garment")[:240],
            "num_timesteps": "18" if resolution == "720p" else "14",
        }

        start_time = time.monotonic()
        async with httpx.AsyncClient(timeout=self.timeout_seconds, follow_redirects=False) as client:
            logger.info(
                "Sending try-on job to external GPU worker %s (category=%s, resolution=%s)",
                self.base_url,
                category,
                resolution,
            )
            response = await client.post(
                f"{self.base_url}/tryon/async",
                headers=headers,
                files=files,
                data=form_data,
            )
            if response.status_code == 404:
                response = await client.post(
                    f"{self.base_url}/tryon",
                    headers=headers,
                    files=files,
                    data=form_data,
                )
            elif response.status_code in (200, 202):
                content_type = (response.headers.get("content-type") or "").lower()
                if "application/json" in content_type or not content_type.startswith("image/"):
                    job_payload = response.json()
                    job_id = job_payload.get("job_id")
                    if not job_id:
                        raise RuntimeError("External GPU worker /tryon/async did not return a job_id")
                    consecutive_poll_errors = 0
                    while True:
                        if time.monotonic() - start_time > self.timeout_seconds:
                            raise RuntimeError(
                                f"External GPU worker timed out after {int(self.timeout_seconds)}s waiting for job {job_id}"
                            )
                        await asyncio.sleep(2.5)
                        try:
                            poll_res = await client.get(
                                f"{self.base_url}/tryon/status/{job_id}",
                                headers=headers,
                            )
                            consecutive_poll_errors = 0
                        except httpx.RequestError as exc:
                            consecutive_poll_errors += 1
                            logger.warning(
                                "Transient poll error (%d/6) for job %s: %s: %s",
                                consecutive_poll_errors,
                                job_id,
                                type(exc).__name__,
                                exc,
                            )
                            if consecutive_poll_errors >= 6:
                                raise RuntimeError(
                                    f"Lost connection to external GPU worker during polling ({type(exc).__name__}: {exc or 'network drop'}). "
                                    "Check that Colab is still running."
                                ) from exc
                            continue
                        if poll_res.status_code != 200:
                            if poll_res.status_code in (502, 503, 504) and consecutive_poll_errors < 5:
                                consecutive_poll_errors += 1
                                continue
                            response = poll_res
                            break
                        poll_ct = (poll_res.headers.get("content-type") or "").lower()
                        if poll_ct.startswith("image/"):
                            response = poll_res
                            break
                        poll_data = poll_res.json()
                        if poll_data.get("status") not in ("queued", "processing"):
                            response = poll_res
                            break

        elapsed_ms = int((time.monotonic() - start_time) * 1000)

        if response.status_code != 200:
            raise RuntimeError(
                format_remote_gpu_error(
                    response.status_code,
                    response.text,
                    response.headers.get("content-type", ""),
                )
            )

        image_data = validate_and_format_output(
            response.content,
            provider_label="External GPU Worker",
            resolution=resolution,
        )
        remote_model = response.headers.get("X-Model-Name") or self.model_label

        return TryOnResult(
            image_data=image_data,
            provider_name=self.get_provider_name(),
            model_name=f"colab:{remote_model}" if "trycloudflare" in self.base_url else f"gpu:{remote_model}",
            resolution=resolution,
            generation_time_ms=elapsed_ms,
            cost_usd=0.0,
            provider_request_id=self.base_url,
        )

    def get_provider_name(self) -> str:
        return "remote_gpu"

    def get_cost_per_generation(self, resolution: str) -> float:
        return 0.0
