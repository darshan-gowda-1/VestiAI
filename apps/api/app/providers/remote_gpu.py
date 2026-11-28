"""
VestiAI AI Provider — Unified ComfyUI_CatVTON_Wrapper Remote Provider
Supports BOTH:
  1. Direct PyTorch Kaggle/Colab Worker (infra/catvton/kaggle_catvton_wrapper_cell.py -> /health + /tryon/async)
  2. ComfyUI Server HTTP Bridge (chflame163/ComfyUI_CatVTON_Wrapper -> /system_stats + /upload/image + /prompt + /history + /view)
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

from app.core.config import settings
from app.providers.base import TryOnResult, VirtualTryOnProvider
from app.providers.comfyui_bridge import (
    ComfyUIClient,
    build_comfyui_workflow,
    encode_rgba_mask_png,
    load_workflow_json,
    resolve_comfy_path,
)
from app.providers.image_utils import inspect_image_size, normalize_to_jpeg, validate_and_format_output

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
    Validate and normalize an external CatVTON worker or ComfyUI base URL.
    Blocks non-HTTP(S) schemes, cloud metadata endpoints, and raw webpage URLs.
    """
    cleaned = (raw_url or "").strip()
    cleaned = re.sub(r"^(?:tunnel\s*url|worker\s*url|comfyui\s*url|url)\s*:\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.strip().rstrip("/")
    if not cleaned:
        raise ValueError("Remote CatVTON GPU / ComfyUI URL cannot be empty")

    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Remote URL must start with http:// or https://")

    hostname = (parsed.hostname or "").lower()
    if hostname in ("metadata.google.internal", "metadata"):
        raise ValueError("Blocked cloud metadata hostname")
    if hostname in NOTEBOOK_WEBPAGE_HOSTS:
        raise ValueError(
            f"'{hostname}' is a webpage URL, not a running CatVTON GPU worker tunnel. "
            "Run the Kaggle/Colab script (or ComfyUI tunnel) and paste the https://....trycloudflare.com Tunnel URL."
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
            "External CatVTON worker rejected X-Worker-Token (401 Unauthorized). "
            "Copy BOTH the Tunnel URL and Worker Token from the same active run."
        )
    if status_code == 524:
        return (
            "External GPU worker timed out behind Cloudflare (>100s, HTTP 524). "
            "Use our async CatVTON worker cell and reconnect in Studio."
        )
    if status_code == 530 or (status_code in (502, 504) and _looks_like_html(body_text, content_type)):
        return (
            f"External CatVTON tunnel is offline or disconnected (HTTP {status_code}). "
            "Re-run the Kaggle/Colab worker cell and reconnect the new Tunnel URL & Worker Token in Studio."
        )
    try:
        payload = json.loads(body_text)
        if isinstance(payload, dict) and payload.get("detail"):
            return f"CatVTON worker error ({status_code}): {str(payload['detail'])[:260]}"
    except ValueError:
        pass
    if _looks_like_html(body_text, content_type):
        return f"External GPU worker returned an HTML error page (HTTP {status_code}). Verify the worker is still running."
    compact = re.sub(r"\s+", " ", (body_text or "")).strip()[:220]
    return f"CatVTON worker error ({status_code}): {compact or 'Unknown error'}"


async def probe_remote_gpu(base_url: str, token: str = "") -> dict[str, Any]:
    """
    Auto-detect either:
      1. Direct PyTorch Kaggle/Colab CatVTON Worker (/health -> service == 'vestiai-catvton-worker')
      2. ComfyUI + chflame163/ComfyUI_CatVTON_Wrapper Server (/system_stats + /object_info/CatVTONWrapper)
    """
    safe_url = validate_remote_gpu_url(base_url)
    clean_token = clean_worker_token(token)
    headers: dict[str, str] = {"X-Worker-Token": clean_token} if clean_token else {}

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
            raise RuntimeError(f"Unable to reach CatVTON GPU / ComfyUI at {safe_url}: {last_exc}") from last_exc

    # If /health returned 200 JSON from our direct worker, validate it
    if res.status_code == 200:
        try:
            data = res.json()
        except ValueError as exc:
            content_type = res.headers.get("content-type", "unknown")
            raise RuntimeError(
                f"Target /health returned non-JSON ({content_type}). "
                "Verify your https://....trycloudflare.com Tunnel URL and that the worker cell is running."
            ) from exc
        if isinstance(data, dict) and data.get("service") == "vestiai-catvton-worker":
            return {**data, "mode": "direct"}
        raise RuntimeError(
            "Connected URL returned an unrecognized /health payload (legacy workers are no longer supported; use ComfyUI_CatVTON_Wrapper worker)."
        )

    # Fallback probe: check if target is a ComfyUI server (port 8188 or tunnel)
    if res.status_code == 404:
        comfy = ComfyUIClient(safe_url, headers=headers)
        try:
            return await comfy.probe()
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(
                f"Server at {safe_url} is neither a VestiAI CatVTON worker nor a ComfyUI instance (HTTP {exc.response.status_code})."
            ) from exc
        except httpx.RequestError as exc:
            raise RuntimeError(f"Unable to probe ComfyUI at {safe_url}: {exc}") from exc

    raise RuntimeError(
        format_remote_gpu_error(
            res.status_code,
            getattr(res, "text", ""),
            res.headers.get("content-type", ""),
        )
    )


class RemoteGPUProvider(VirtualTryOnProvider):
    """Unified provider executing chflame163/ComfyUI_CatVTON_Wrapper via Direct Worker or ComfyUI Bridge."""

    def __init__(
        self,
        base_url: str,
        token: str = "",
        model_label: str = "comfyui-catvton-wrapper",
        mode: str = "direct",
        timeout_seconds: float = float(settings.COMFYUI_TIMEOUT_SECONDS),
    ):
        self.base_url = validate_remote_gpu_url(base_url)
        self.token = clean_worker_token(token)
        self.model_label = model_label
        self.mode = mode if mode in ("direct", "comfyui") else "direct"
        self.timeout_seconds = timeout_seconds

    async def _run_comfyui_bridge(
        self,
        person_jpeg: bytes,
        garment_jpeg: bytes,
        mask_image: Optional[bytes],
        resolution: str,
        category: str,
        mask_grow: int,
        steps: int,
        cfg: float,
        mixed_precision: str,
        seed: int,
    ) -> TryOnResult:
        workflow_path = resolve_comfy_path(settings.COMFYUI_WORKFLOW_PATH)
        node_map_path = resolve_comfy_path(settings.COMFYUI_NODE_MAP_PATH)
        template = load_workflow_json(workflow_path)
        mapping = load_workflow_json(node_map_path)

        headers = {"X-Worker-Token": self.token} if self.token else {}
        comfy = ComfyUIClient(self.base_url, headers=headers, timeout=int(self.timeout_seconds))
        person_size = inspect_image_size(person_jpeg)
        actual_seed = seed if seed >= 0 else int(time.time()) % (2**31)

        start_time = time.monotonic()
        async with httpx.AsyncClient(timeout=120.0, follow_redirects=False) as client:
            person_ref = await comfy.upload_bytes(client, person_jpeg, "person.jpg")
            garment_ref = await comfy.upload_bytes(client, garment_jpeg, "garment.jpg")

            mask_ref: Optional[str] = None
            if (mapping.get("nodes") or {}).get("mask_image"):
                mask_png = encode_rgba_mask_png(mask_image, person_size, category)
                mask_ref = await comfy.upload_bytes(client, mask_png, "mask.png")

            workflow = build_comfyui_workflow(
                template,
                mapping,
                {"person_image": person_ref, "garment_image": garment_ref, "mask_image": mask_ref},
                {
                    "category": category,
                    "mask_grow": mask_grow,
                    "precision": mixed_precision,
                    "seed": actual_seed,
                    "steps": steps,
                    "cfg": cfg,
                },
            )
            prompt_id = await comfy.queue_prompt(client, workflow)
            image_info = await comfy.wait_for_output(client, prompt_id)
            raw_out = await comfy.download_image(client, image_info)

        elapsed_ms = int((time.monotonic() - start_time) * 1000)
        image_data = validate_and_format_output(
            raw_out,
            provider_label="ComfyUI CatVTON_Wrapper",
            resolution=resolution,
        )
        return TryOnResult(
            image_data=image_data,
            provider_name=self.get_provider_name(),
            model_name="comfyui:catvton-wrapper",
            resolution=resolution,
            generation_time_ms=elapsed_ms,
            cost_usd=0.0,
            provider_request_id=prompt_id,
        )

    async def _run_direct_worker(
        self,
        person_jpeg: bytes,
        garment_jpeg: bytes,
        mask_image: Optional[bytes],
        resolution: str,
        category: str,
        mask_grow: int,
        steps: int,
        cfg: float,
        mixed_precision: str,
        seed: int,
    ) -> TryOnResult:
        headers = {"X-Worker-Token": self.token} if self.token else {}
        files: dict[str, tuple[str, bytes, str]] = {
            "person_image": ("person.jpg", person_jpeg, "image/jpeg"),
            "garment_image": ("garment.jpg", garment_jpeg, "image/jpeg"),
        }
        if mask_image:
            files["mask_image"] = ("mask.png", mask_image, "image/png")

        form_data = {
            "category": category,
            "resolution": resolution,
            "mask_grow": str(mask_grow),
            "mixed_precision": mixed_precision,
            "steps": str(steps),
            "cfg": str(cfg),
            "seed": str(seed),
        }

        start_time = time.monotonic()
        async with httpx.AsyncClient(timeout=self.timeout_seconds, follow_redirects=False) as client:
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
                        raise RuntimeError("CatVTON worker /tryon/async did not return a job_id")
                    consecutive_poll_errors = 0
                    while True:
                        if time.monotonic() - start_time > self.timeout_seconds:
                            raise RuntimeError(
                                f"CatVTON worker timed out after {int(self.timeout_seconds)}s waiting for job {job_id}"
                            )
                        await asyncio.sleep(2.0)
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
                                    f"Lost connection to CatVTON worker during polling ({type(exc).__name__}: {exc or 'network drop'})."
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
            provider_label="CatVTON Wrapper Worker",
            resolution=resolution,
        )
        remote_model = response.headers.get("X-Model-Name") or self.model_label
        prefix = "colab" if "trycloudflare" in self.base_url else "gpu"
        return TryOnResult(
            image_data=image_data,
            provider_name=self.get_provider_name(),
            model_name=f"{prefix}:{remote_model}",
            resolution=resolution,
            generation_time_ms=elapsed_ms,
            cost_usd=0.0,
            provider_request_id=self.base_url,
        )

    async def generate_tryon(
        self,
        person_image: bytes,
        garment_image: bytes,
        prompt: str,
        resolution: str = "720p",
        category: str = "jacket",
        garment_description: Optional[str] = None,
        mask_image: Optional[bytes] = None,
        mask_grow: int = 25,
        steps: int = 40,
        cfg: float = 2.5,
        mixed_precision: str = "fp16",
        seed: int = 42,
    ) -> TryOnResult:
        if resolution not in ("480p", "720p"):
            raise ValueError(f"Unsupported resolution: {resolution}. Use 480p or 720p.")

        max_dim = settings.COMFYUI_MAX_LONG_EDGE if resolution == "720p" else min(768, settings.COMFYUI_MAX_LONG_EDGE)
        person_jpeg = normalize_to_jpeg(person_image, max_dim=max_dim)
        garment_jpeg = normalize_to_jpeg(garment_image, max_dim=max_dim)

        if self.mode == "comfyui":
            return await self._run_comfyui_bridge(
                person_jpeg,
                garment_jpeg,
                mask_image,
                resolution,
                category,
                mask_grow,
                steps,
                cfg,
                mixed_precision,
                seed,
            )
        return await self._run_direct_worker(
            person_jpeg,
            garment_jpeg,
            mask_image,
            resolution,
            category,
            mask_grow,
            steps,
            cfg,
            mixed_precision,
            seed,
        )

    def get_provider_name(self) -> str:
        return "catvton_remote"

    def get_cost_per_generation(self, resolution: str) -> float:
        return 0.0


CatVTONRemoteProvider = RemoteGPUProvider
