"""
VestiAI AI Provider - Free Open Virtual Try-On Cascade (Category-Specialized)
Routes each garment category to the highest-fidelity open diffusion architecture:
  - Outerwear / Jackets / Blazers / Trenches -> BoyuanJiang/FitDiT (expanded bottom mask so coats drape past waist)
  - Shirts / T-Shirts / Knitwear -> yisol/IDM-VTON (garment-only text conditioning, crisp collars & sleeves)
  - Dresses / Trousers / Skirts -> BoyuanJiang/FitDiT (Dresses / Lower-body mask preserving aspect ratio)
  - Failover cascade: franciszzj/Leffa -> Nymbo/Virtual-Try-On -> levihsu/OOTDiffusion -> fashn-ai/fashn-vton-1.5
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
from app.providers.image_utils import (
    inspect_image_size,
    normalize_to_jpeg,
    validate_and_format_output,
)

logger = logging.getLogger("vestiai.providers.free_vton")

UPPER_SHIRT_CATEGORIES = {"tshirt", "shirt"}
JACKET_CATEGORIES = {"jacket"}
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
    timeout_seconds: float = 80.0


SPACE_REGISTRY: dict[str, GradioVTONSpace] = {
    "fitdit_outerwear": GradioVTONSpace(
        key="fitdit_outerwear",
        space_id="BoyuanJiang/FitDiT",
        model_name="fitdit-outerwear",
        base_url="https://boyuanjiang-fitdit.hf.space",
        api_prefix="/gradio_api",
        endpoint="/process",
        timeout_seconds=85.0,
    ),
    "fitdit_dress": GradioVTONSpace(
        key="fitdit_dress",
        space_id="BoyuanJiang/FitDiT",
        model_name="fitdit-dress",
        base_url="https://boyuanjiang-fitdit.hf.space",
        api_prefix="/gradio_api",
        endpoint="/process",
        timeout_seconds=85.0,
    ),
    "fitdit_lower": GradioVTONSpace(
        key="fitdit_lower",
        space_id="BoyuanJiang/FitDiT",
        model_name="fitdit-lower",
        base_url="https://boyuanjiang-fitdit.hf.space",
        api_prefix="/gradio_api",
        endpoint="/process",
        timeout_seconds=85.0,
    ),
    "idm_vton": GradioVTONSpace(
        key="idm_vton",
        space_id="yisol/IDM-VTON",
        model_name="idm-vton",
        base_url="https://yisol-idm-vton.hf.space",
        api_prefix="",
        endpoint="/tryon",
        timeout_seconds=75.0,
    ),
    "leffa_hd": GradioVTONSpace(
        key="leffa_hd",
        space_id="franciszzj/Leffa",
        model_name="leffa-viton-hd",
        base_url="https://franciszzj-leffa.hf.space",
        api_prefix="/gradio_api",
        endpoint="/leffa_predict_vt",
        timeout_seconds=80.0,
    ),
    "leffa_dc": GradioVTONSpace(
        key="leffa_dc",
        space_id="franciszzj/Leffa",
        model_name="leffa-dress-code",
        base_url="https://franciszzj-leffa.hf.space",
        api_prefix="/gradio_api",
        endpoint="/leffa_predict_vt",
        timeout_seconds=80.0,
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
        timeout_seconds=60.0,
    ),
}


def select_spaces_for_category(category: str) -> list[GradioVTONSpace]:
    """Return ordered list of free VTON engines optimized for the given garment category."""
    cat = (category or "jacket").lower().strip()
    if cat in JACKET_CATEGORIES:
        keys = ["fitdit_outerwear", "leffa_hd", "idm_vton", "nymbo_vton", "ootd_hd", "fashn_vton"]
    elif cat in DRESS_CATEGORIES:
        keys = ["fitdit_dress", "leffa_dc", "ootd_dc", "fashn_vton"]
    elif cat in LOWER_CATEGORIES:
        keys = ["fitdit_lower", "leffa_dc", "ootd_dc", "fashn_vton"]
    else:
        keys = ["idm_vton", "leffa_hd", "nymbo_vton", "ootd_hd", "fashn_vton"]
    return [SPACE_REGISTRY[k] for k in keys]


def _should_auto_crop_portrait(person_jpeg: bytes) -> bool:
    """Enable IDM-VTON 3:4 auto-crop when image framing differs strongly from 3:4."""
    try:
        w, h = inspect_image_size(person_jpeg)
        if h <= 0:
            return False
        aspect = w / h
        return abs(aspect - 0.75) > 0.14
    except Exception:
        return False


def _build_gradio_payload(
    space_key: str,
    person_file: dict[str, Any],
    garment_file: dict[str, Any],
    category: str,
    garment_description: str,
    auto_crop: bool = False,
) -> list[Any]:
    """Build endpoint-specific Gradio call arguments uniformly."""
    cat = (category or "jacket").lower().strip()
    short_desc = (garment_description or f"tailored {cat}").strip()[:240]

    if space_key in ("idm_vton", "nymbo_vton"):
        editor_value = {"background": person_file, "layers": [], "composite": None}
        return [editor_value, garment_file, short_desc, True, auto_crop, 35, 42]

    if space_key in ("leffa_hd", "leffa_dc"):
        vt_model = "dress_code" if space_key == "leffa_dc" else "viton_hd"
        vt_garment = "dresses" if cat in DRESS_CATEGORIES else (
            "lower_body" if cat in LOWER_CATEGORIES else "upper_body"
        )
        return [person_file, garment_file, False, 30, 2.5, 42, vt_model, vt_garment, False]

    if space_key == "ootd_hd":
        return [person_file, garment_file, 1, 24, 2.0, 42]

    if space_key == "ootd_dc":
        ootd_cat = "Dress" if cat in DRESS_CATEGORIES else (
            "Lower-body" if cat in LOWER_CATEGORIES else "Upper-body"
        )
        return [person_file, garment_file, ootd_cat, 1, 24, 2.0, 42]

    if space_key == "fashn_vton":
        fashn_cat = "one-pieces" if cat in DRESS_CATEGORIES else (
            "bottoms" if cat in LOWER_CATEGORIES else "tops"
        )
        return [person_file, garment_file, fashn_cat, "flat-lay", 32, 1.5, 42, True]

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


async def _invoke_gradio_sse(
    space: GradioVTONSpace,
    endpoint: str,
    data: list[Any],
    headers: dict[str, str],
    timeout_val: float,
) -> tuple[Any, str]:
    """Execute POST /call + GET SSE stream cleanly in its own HTTP connection context."""
    base_api = f"{space.base_url}{space.api_prefix}"
    last_exc: Optional[Exception] = None

    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=timeout_val, follow_redirects=True) as client:
                call_res = await client.post(
                    f"{base_api}/call{endpoint}",
                    headers={**headers, "Content-Type": "application/json"},
                    json={"data": data},
                )
                if call_res.status_code != 200:
                    raise RuntimeError(
                        f"Invoke failed ({call_res.status_code}): {call_res.text[:180]}"
                    )
                event_id = call_res.json().get("event_id")
                if not event_id:
                    raise RuntimeError(f"Missing event_id from {space.space_id}")

                current_event = ""
                async with client.stream(
                    "GET",
                    f"{base_api}/call{endpoint}/{event_id}",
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
                                detail = (
                                    raw_data[:240]
                                    if raw_data != "null"
                                    else "Space inference error"
                                )
                                raise RuntimeError(f"{space.space_id} error: {detail}")
                            if current_event == "complete":
                                return json.loads(raw_data), event_id

                raise RuntimeError(f"Stream ended without output from {space.space_id}")
        except httpx.TransportError as exc:
            last_exc = exc
            if attempt == 0:
                logger.debug("Retrying %s%s after transient transport error: %s", space.space_id, endpoint, exc)
                continue
            raise RuntimeError(f"Connection reset by {space.space_id}: {exc}") from exc

    raise RuntimeError(f"Failed invoking {space.space_id}: {last_exc}")


class FreeVTONProvider(VirtualTryOnProvider):
    """
    Zero-cost virtual try-on provider backed by category-specialized open Hugging Face Spaces
    (FitDiT for outerwear/dresses/bottoms, IDM-VTON for shirts/knitwear, Leffa/OOTDiffusion/FASHN failover).
    """

    def __init__(self, hf_token: Optional[str] = None, timeout_seconds: Optional[float] = None):
        raw_token = hf_token if hf_token is not None else settings.HF_TOKEN
        self.hf_token = raw_token.strip() if raw_token and raw_token != "replace_me" else ""
        self.timeout_override = timeout_seconds

    def _auth_headers(self) -> dict[str, str]:
        if self.hf_token:
            return {"Authorization": f"Bearer {self.hf_token}"}
        return {}

    async def _upload_pair(
        self,
        space: GradioVTONSpace,
        person_jpeg: bytes,
        garment_jpeg: bytes,
        headers: dict[str, str],
        timeout_val: float,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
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
        return p_obj, g_obj

    async def _run_fitdit(
        self,
        space: GradioVTONSpace,
        p_obj: dict[str, Any],
        g_obj: dict[str, Any],
        headers: dict[str, str],
        timeout_val: float,
    ) -> tuple[Any, str]:
        """Run FitDiT mask generator with category-calibrated bounding box expansion + DiT synthesis."""
        if space.key == "fitdit_dress":
            mask_args = [p_obj, "Dresses", -5, 160, -10, 10]
        elif space.key == "fitdit_lower":
            mask_args = [p_obj, "Lower-body", 0, 35, -8, 8]
        else:
            # Expand bottom mask (+195px) so tailored blazers & trench coats drape past the belt naturally
            mask_args = [p_obj, "Upper-body", -8, 195, -12, 12]

        mask_res, _ = await _invoke_gradio_sse(space, "/generate_mask", mask_args, headers, timeout_val)
        if not isinstance(mask_res, list) or len(mask_res) < 2:
            raise RuntimeError(f"Unexpected mask payload from {space.space_id}")

        process_args = [p_obj, g_obj, mask_res[0], mask_res[1], 25, 2.0, 42, 1, "768x1024"]
        return await _invoke_gradio_sse(space, "/process", process_args, headers, timeout_val)

    async def _run_space(
        self,
        space: GradioVTONSpace,
        person_jpeg: bytes,
        garment_jpeg: bytes,
        category: str,
        garment_description: str,
    ) -> tuple[bytes, str]:
        """Execute upload -> inference -> SSE -> result download on a single Gradio Space."""
        timeout_val = self.timeout_override if self.timeout_override is not None else space.timeout_seconds
        headers = self._auth_headers()
        p_obj, g_obj = await self._upload_pair(space, person_jpeg, garment_jpeg, headers, timeout_val)

        if space.key.startswith("fitdit_"):
            completed_payload, event_id = await self._run_fitdit(
                space, p_obj, g_obj, headers, timeout_val
            )
        else:
            auto_crop = _should_auto_crop_portrait(person_jpeg) if space.key in ("idm_vton", "nymbo_vton") else False
            payload = _build_gradio_payload(
                space.key,
                p_obj,
                g_obj,
                category,
                garment_description,
                auto_crop=auto_crop,
            )
            completed_payload, event_id = await _invoke_gradio_sse(
                space, space.endpoint, payload, headers, timeout_val
            )

        file_ref = _extract_image_reference(completed_payload)
        if not file_ref:
            raise RuntimeError(f"No image returned by {space.space_id}")

        image_url = _resolve_safe_result_url(space, file_ref)
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as dl_client:
            img_res = await dl_client.get(image_url, headers=headers)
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
        garment_description: Optional[str] = None,
    ) -> TryOnResult:
        if resolution not in ("480p", "720p"):
            raise ValueError(f"Unsupported resolution: {resolution}. Use 480p or 720p.")

        person_jpeg = normalize_to_jpeg(person_image, max_dim=1536)
        garment_jpeg = normalize_to_jpeg(garment_image, max_dim=1536)

        # Prefer pure garment text descriptor for VTON diffusion encoders over meta edit prompts
        clean_desc = (garment_description or f"{category} garment").strip()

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
                    garment_description=clean_desc,
                )
                formatted = validate_and_format_output(
                    raw_result,
                    provider_label=space.space_id,
                    resolution=resolution,
                )
                elapsed_ms = int((time.monotonic() - start_time) * 1000)
                logger.info(
                    "Free VTON complete via %s (%s): %d bytes in %dms",
                    space.space_id,
                    space.model_name,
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
