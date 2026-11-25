"""
VestiAI AI Provider - Free Open Virtual Try-On Cascade
Uses zero-cost Hugging Face Gradio inference endpoints:
  - yisol/IDM-VTON (upper body, high-fidelity garment & identity preservation)
  - nymbo/Virtual-Try-On (IDM-VTON mirror fallback)
  - levihsu/OOTDiffusion (HD upper body + Dress / Lower-body DC pipeline)
  - fashn-ai/fashn-vton-1.5 (mask-free tops / bottoms / one-pieces fallback)
No paid API keys required out of the box; optional HF_TOKEN expands ZeroGPU quota.
"""
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urlparse

import httpx

from app.core.config import settings
from app.providers.base import TryOnResult, VirtualTryOnProvider
from app.providers.image_utils import normalize_to_jpeg, validate_and_format_output

logger = logging.getLogger("vestiai.providers.free_vton")

UPPER_CATEGORIES = {"tshirt", "shirt", "jacket"}
LOWER_CATEGORIES = {"trousers", "skirt"}
DRESS_CATEGORIES = {"dress"}


@dataclass(frozen=True)
class GradioVTONSpace:
    """Configuration for a free Gradio-hosted open virtual try-on Space."""

    key: str
    space_id: str
    model_name: str
    base_url: str
    api_prefix: str
    endpoint: str
    timeout_seconds: float = 75.0


SPACE_REGISTRY: dict[str, GradioVTONSpace] = {
    "idm_vton": GradioVTONSpace(
        key="idm_vton",
        space_id="yisol/IDM-VTON",
        model_name="idm-vton",
        base_url="https://yisol-idm-vton.hf.space",
        api_prefix="",
        endpoint="/tryon",
        timeout_seconds=75.0,
    ),
    "nymbo_vton": GradioVTONSpace(
        key="nymbo_vton",
        space_id="Nymbo/Virtual-Try-On",
        model_name="nymbo-idm-vton",
        base_url="https://nymbo-virtual-try-on.hf.space",
        api_prefix="",
        endpoint="/tryon",
        timeout_seconds=75.0,
    ),
    "ootd_hd": GradioVTONSpace(
        key="ootd_hd",
        space_id="levihsu/OOTDiffusion",
        model_name="ootdiffusion-hd",
        base_url="https://levihsu-ootdiffusion.hf.space",
        api_prefix="/gradio_api",
        endpoint="/process_hd",
        timeout_seconds=75.0,
    ),
    "ootd_dc": GradioVTONSpace(
        key="ootd_dc",
        space_id="levihsu/OOTDiffusion",
        model_name="ootdiffusion-dc",
        base_url="https://levihsu-ootdiffusion.hf.space",
        api_prefix="/gradio_api",
        endpoint="/process_dc",
        timeout_seconds=75.0,
    ),
    "fashn_vton": GradioVTONSpace(
        key="fashn_vton",
        space_id="fashn-ai/fashn-vton-1.5",
        model_name="fashn-vton-1.5",
        base_url="https://fashn-ai-fashn-vton-1-5.hf.space",
        api_prefix="/gradio_api",
        endpoint="/try_on",
        timeout_seconds=65.0,
    ),
}


def select_spaces_for_category(category: str) -> list[GradioVTONSpace]:
    """Return ordered list of free VTON spaces suited for the garment category."""
    cat = (category or "jacket").lower().strip()
    if cat in LOWER_CATEGORIES or cat in DRESS_CATEGORIES:
        keys = ["ootd_dc", "fashn_vton"]
    else:
        keys = ["idm_vton", "nymbo_vton", "ootd_hd", "fashn_vton"]
    return [SPACE_REGISTRY[k] for k in keys]


def _build_gradio_payload(
    space_key: str,
    person_file: dict[str, Any],
    garment_file: dict[str, Any],
    category: str,
    prompt: str,
) -> list[Any]:
    """Build endpoint-specific Gradio call arguments uniformly."""
    cat = (category or "jacket").lower().strip()
    short_desc = (prompt or f"{cat} garment").strip()[:220]

    if space_key in ("idm_vton", "nymbo_vton"):
        editor_value = {"background": person_file, "layers": [], "composite": None}
        return [editor_value, garment_file, short_desc, True, False, 30, 42]

    if space_key == "ootd_hd":
        return [person_file, garment_file, 1, 20, 2.0, 42]

    if space_key == "ootd_dc":
        ootd_cat = "Dress" if cat in DRESS_CATEGORIES else (
            "Lower-body" if cat in LOWER_CATEGORIES else "Upper-body"
        )
        return [person_file, garment_file, ootd_cat, 1, 20, 2.0, 42]

    if space_key == "fashn_vton":
        fashn_cat = "one-pieces" if cat in DRESS_CATEGORIES else (
            "bottoms" if cat in LOWER_CATEGORIES else "tops"
        )
        return [person_file, garment_file, fashn_cat, "flat-lay", 30, 1.5, 42, True]

    raise ValueError(f"Unsupported Gradio VTON space key: {space_key}")


def _extract_image_reference(data: Any) -> Optional[dict[str, Any]]:
    """Recursively locate the first Gradio FileData / image dictionary in SSE output."""
    if isinstance(data, dict):
        if "image" in data and isinstance(data["image"], dict):
            return data["image"]
        if data.get("url") or data.get("path"):
            return data
        for val in data.values():
            found = _extract_image_reference(val)
            if found:
                return found
    elif isinstance(data, list):
        for item in data:
            found = _extract_image_reference(item)
            if found:
                return found
    return None


def _resolve_safe_result_url(space: GradioVTONSpace, file_ref: dict[str, Any]) -> str:
    """Resolve and SSRF-check the result download URL against the Space origin."""
    raw_url = file_ref.get("url")
    raw_path = file_ref.get("path")

    if raw_url and raw_url.startswith("https://"):
        expected_host = urlparse(space.base_url).netloc.lower()
        actual_host = urlparse(raw_url).netloc.lower()
        if actual_host != expected_host:
            raise RuntimeError(
                f"Blocked unexpected image host from {space.space_id}: {actual_host}"
            )
        return raw_url

    if raw_path:
        return f"{space.base_url}{space.api_prefix}/file={raw_path}"

    raise RuntimeError(f"No output file path returned by {space.space_id}")


class FreeVTONProvider(VirtualTryOnProvider):
    """
    Zero-cost virtual try-on provider backed by open Hugging Face Spaces
    (IDM-VTON, OOTDiffusion, FASHN VTON 1.5) with automatic failover.
    """

    def __init__(self, hf_token: Optional[str] = None, timeout_seconds: Optional[float] = None):
        raw_token = hf_token if hf_token is not None else settings.HF_TOKEN
        self.hf_token = raw_token.strip() if raw_token and raw_token != "replace_me" else ""
        self.timeout_override = timeout_seconds

    def _auth_headers(self) -> dict[str, str]:
        if self.hf_token:
            return {"Authorization": f"Bearer {self.hf_token}"}
        return {}

    async def _run_space(
        self,
        space: GradioVTONSpace,
        person_jpeg: bytes,
        garment_jpeg: bytes,
        category: str,
        prompt: str,
    ) -> tuple[bytes, str]:
        """Execute upload -> predict -> SSE wait -> download on a single Gradio Space."""
        timeout_val = float(self.timeout_override or space.timeout_seconds)
        headers = self._auth_headers()
        base_api = f"{space.base_url}{space.api_prefix}"

        async with httpx.AsyncClient(timeout=timeout_val, follow_redirects=True) as client:
            upload_res = await client.post(
                f"{base_api}/upload",
                headers=headers,
                files=[
                    ("files", ("person.jpg", person_jpeg, "image/jpeg")),
                    ("files", ("garment.jpg", garment_jpeg, "image/jpeg")),
                ],
            )
            if upload_res.status_code != 200:
                raise RuntimeError(
                    f"Upload failed ({upload_res.status_code}): {upload_res.text[:180]}"
                )
            uploaded_paths = upload_res.json()
            if not isinstance(uploaded_paths, list) or len(uploaded_paths) < 2:
                raise RuntimeError(f"Unexpected upload response from {space.space_id}")

            p_obj = {"path": uploaded_paths[0], "meta": {"_type": "gradio.FileData"}}
            g_obj = {"path": uploaded_paths[1], "meta": {"_type": "gradio.FileData"}}
            payload = {
                "data": _build_gradio_payload(space.key, p_obj, g_obj, category, prompt)
            }

            call_res = await client.post(
                f"{base_api}/call{space.endpoint}",
                headers={**headers, "Content-Type": "application/json"},
                json=payload,
            )
            if call_res.status_code != 200:
                raise RuntimeError(
                    f"Invoke failed ({call_res.status_code}): {call_res.text[:180]}"
                )
            event_id = call_res.json().get("event_id")
            if not event_id:
                raise RuntimeError(f"Missing event_id from {space.space_id}")

            current_event = ""
            completed_payload: Any = None

            async with client.stream(
                "GET",
                f"{base_api}/call{space.endpoint}/{event_id}",
                headers=headers,
            ) as stream:
                if stream.status_code != 200:
                    raise RuntimeError(
                        f"SSE stream failed ({stream.status_code}) on {space.space_id}"
                    )
                async for line in stream.aiter_lines():
                    if not line:
                        continue
                    if line.startswith("event:"):
                        current_event = line.split(":", 1)[1].strip()
                    elif line.startswith("data:"):
                        raw_data = line.split(":", 1)[1].strip()
                        if current_event == "error":
                            detail = raw_data[:240] if raw_data != "null" else "Space inference error"
                            raise RuntimeError(f"{space.space_id} error: {detail}")
                        if current_event == "complete":
                            completed_payload = json.loads(raw_data)
                            break

            if completed_payload is None:
                raise RuntimeError(f"Stream ended without output from {space.space_id}")

            file_ref = _extract_image_reference(completed_payload)
            if not file_ref:
                raise RuntimeError(f"No image returned by {space.space_id}")

            image_url = _resolve_safe_result_url(space, file_ref)
            img_res = await client.get(image_url, headers=headers)
            if img_res.status_code != 200:
                raise RuntimeError(
                    f"Result download failed ({img_res.status_code}) from {space.space_id}"
                )

            return img_res.content, f"{space.space_id}:{event_id}"

    async def generate_tryon(
        self,
        person_image: bytes,
        garment_image: bytes,
        prompt: str,
        resolution: str = "720p",
        category: str = "jacket",
    ) -> TryOnResult:
        if resolution not in ("480p", "720p"):
            raise ValueError(f"Unsupported resolution: {resolution}. Use 480p or 720p.")

        person_jpeg = normalize_to_jpeg(person_image, max_dim=1536)
        garment_jpeg = normalize_to_jpeg(garment_image, max_dim=1536)

        candidates = select_spaces_for_category(category)
        errors: list[str] = []
        start_time = time.monotonic()

        for space in candidates:
            try:
                logger.info(
                    "Submitting free VTON request to %s (category=%s, resolution=%s)",
                    space.space_id,
                    category,
                    resolution,
                )
                raw_result, req_id = await self._run_space(
                    space=space,
                    person_jpeg=person_jpeg,
                    garment_jpeg=garment_jpeg,
                    category=category,
                    prompt=prompt,
                )
                formatted = validate_and_format_output(
                    raw_result,
                    provider_label=space.space_id,
                    resolution=resolution,
                )
                elapsed_ms = int((time.monotonic() - start_time) * 1000)
                logger.info(
                    "Free VTON complete via %s: %d bytes in %dms",
                    space.space_id,
                    len(formatted),
                    elapsed_ms,
                )
                return TryOnResult(
                    image_data=formatted,
                    provider_name=self.get_provider_name(),
                    model_name=space.model_name,
                    resolution=resolution,
                    generation_time_ms=elapsed_ms,
                    cost_usd=0.0,
                    provider_request_id=req_id,
                )
            except Exception as exc:
                logger.warning("Free VTON engine %s unavailable (%s); trying fallback", space.space_id, exc)
                errors.append(f"{space.space_id}: {str(exc)[:140]}")

        raise RuntimeError(
            "All free Hugging Face VTON engines are currently busy or hit anonymous ZeroGPU quota. "
            "Set a free HF_TOKEN (huggingface.co/settings/tokens) or GEMINI_API_KEY in .env for dedicated quota. "
            f"Details: {' | '.join(errors)}"
        )

    def get_provider_name(self) -> str:
        return "free_vton"

    def get_cost_per_generation(self, resolution: str) -> float:
        return 0.0
