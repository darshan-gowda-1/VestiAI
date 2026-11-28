"""
VestiAI ComfyUI HTTP Bridge & API Workflow Patcher (ComfyUI_CatVTON_Wrapper)
Adapted cleanly from catvton_anywear_integration for headless external ComfyUI servers.
"""
import asyncio
import json
import time
import uuid
from io import BytesIO
from pathlib import Path
from typing import Any, Optional

import httpx
from PIL import Image, ImageDraw, ImageOps

from app.core.config import ROOT_DIR, settings


def resolve_comfy_path(configured: str) -> Path:
    p = Path(configured)
    return p if p.is_absolute() else (ROOT_DIR / p).resolve()


def load_workflow_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Required ComfyUI workflow file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def patch_workflow_input(
    workflow: dict[str, Any],
    node_id: Optional[str],
    input_name: str,
    value: Any,
) -> None:
    if not node_id:
        return
    node = workflow.get(str(node_id))
    if node is None:
        raise KeyError(f"node_map references missing ComfyUI workflow node {node_id}")
    inputs = node.setdefault("inputs", {})
    if input_name not in inputs:
        raise KeyError(f"ComfyUI node {node_id} has no input '{input_name}'. Check node_map.json.")
    inputs[input_name] = value


def build_comfyui_workflow(
    template: dict[str, Any],
    mapping: dict[str, Any],
    uploaded: dict[str, Optional[str]],
    options: dict[str, Any],
) -> dict[str, Any]:
    """Patch exported ComfyUI API workflow JSON with uploaded images and CatVTON parameters."""
    workflow = json.loads(json.dumps(template))
    nodes = mapping.get("nodes", {})

    for key in ("person_image", "garment_image", "mask_image"):
        if uploaded.get(key):
            cfg = nodes.get(key)
            if not cfg:
                if key == "mask_image":
                    continue
                raise ValueError(f"Configure nodes.{key} in node_map.json using the exported ComfyUI workflow.")
            patch_workflow_input(workflow, str(cfg["id"]), cfg.get("input", "image"), uploaded[key])

    option_map = {
        "mask_grow": ("mask_grow", options.get("mask_grow")),
        "precision": ("precision", options.get("precision")),
        "seed": ("seed", options.get("seed")),
        "steps": ("steps", options.get("steps")),
        "cfg": ("cfg", options.get("cfg")),
    }
    for key, (map_key, value) in option_map.items():
        cfg = nodes.get(map_key)
        if cfg and value is not None:
            patch_workflow_input(workflow, str(cfg["id"]), cfg.get("input", key), value)

    # Also update HumanPartsUltra toggle if present when category changes
    cat = (options.get("category") or "jacket").lower().strip()
    for node in workflow.values():
        if isinstance(node, dict) and node.get("class_type") == "LayerMask: HumanPartsUltra":
            inputs = node.get("inputs", {})
            inputs["top_clothes"] = cat in ("tshirt", "shirt", "jacket", "dress")
            inputs["bottom_clothes"] = cat in ("trousers", "skirt", "dress")

    return workflow


def encode_rgba_mask_png(mask_bytes: Optional[bytes], person_size: tuple[int, int], category: str) -> bytes:
    """
    Encode an RGB/grayscale mask (or generate a category-appropriate fallback mask)
    as RGBA PNG where both RGB and Alpha channels store the binary mask.
    """
    w, h = person_size
    if mask_bytes:
        opened = Image.open(BytesIO(mask_bytes))
        gray = (ImageOps.exif_transpose(opened) or opened).convert("L")
        if gray.size != (w, h):
            gray = gray.resize((w, h), Image.Resampling.NEAREST)
    else:
        gray = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(gray)
        cat = (category or "jacket").lower().strip()
        if cat == "dress":
            box = (int(w * 0.18), int(h * 0.18), int(w * 0.82), int(h * 0.86))
        elif cat in ("trousers", "skirt"):
            box = (int(w * 0.22), int(h * 0.45), int(w * 0.78), int(h * 0.92))
        else:
            box = (int(w * 0.16), int(h * 0.18), int(w * 0.84), int(h * 0.68))
        draw.rectangle(box, fill=255)

    rgba = Image.merge("RGBA", (gray, gray, gray, gray))
    out = BytesIO()
    rgba.save(out, format="PNG")
    return out.getvalue()


class ComfyUIClient:
    """Async HTTP client targeting ComfyUI (/system_stats, /upload/image, /prompt, /history, /view)."""

    def __init__(
        self,
        base_url: str,
        headers: Optional[dict[str, str]] = None,
        timeout: int = settings.COMFYUI_TIMEOUT_SECONDS,
        poll_interval: float = settings.COMFYUI_POLL_INTERVAL_SECONDS,
    ):
        self.base_url = base_url.rstrip("/")
        self.headers = headers or {}
        self.timeout = timeout
        self.poll_interval = poll_interval

    async def probe(self) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=False) as client:
            stats_res = await client.get(f"{self.base_url}/system_stats", headers=self.headers)
            stats_res.raise_for_status()
            stats = stats_res.json()
            node_res = await client.get(f"{self.base_url}/object_info/CatVTONWrapper", headers=self.headers)
            if node_res.status_code != 200 or "CatVTONWrapper" not in node_res.text:
                raise RuntimeError(
                    "Connected to ComfyUI, but custom node 'CatVTONWrapper' (chflame163/ComfyUI_CatVTON_Wrapper) is not installed."
                )
        devices = stats.get("devices") or []
        gpu_name = devices[0].get("name", "ComfyUI CUDA GPU") if devices else "ComfyUI CUDA GPU"
        vram_bytes = devices[0].get("vram_total", 0) if devices else 0
        return {
            "status": "healthy",
            "service": "comfyui-catvton-wrapper",
            "engine": "comfyui-bridge",
            "model": "comfyui-catvton-wrapper",
            "mode": "comfyui",
            "gpu_name": gpu_name,
            "vram_gb": round(float(vram_bytes) / 1e9, 2) if vram_bytes else 0.0,
        }

    async def upload_bytes(self, client: httpx.AsyncClient, data: bytes, filename: str, subfolder: str = "vestiai") -> str:
        content_type = "image/png" if filename.endswith(".png") else "image/jpeg"
        res = await client.post(
            f"{self.base_url}/upload/image",
            headers=self.headers,
            files={"image": (filename, data, content_type)},
            data={"type": "input", "overwrite": "true", "subfolder": subfolder},
        )
        res.raise_for_status()
        payload = res.json()
        name = payload.get("name", filename)
        folder = payload.get("subfolder", subfolder)
        return f"{folder}/{name}" if folder else name

    async def queue_prompt(self, client: httpx.AsyncClient, workflow: dict[str, Any]) -> str:
        res = await client.post(
            f"{self.base_url}/prompt",
            headers=self.headers,
            json={"prompt": workflow, "client_id": str(uuid.uuid4())},
        )
        res.raise_for_status()
        data = res.json()
        if "prompt_id" not in data:
            raise RuntimeError(f"ComfyUI did not return prompt_id: {data}")
        return str(data["prompt_id"])

    async def wait_for_output(self, client: httpx.AsyncClient, prompt_id: str) -> dict[str, Any]:
        deadline = time.monotonic() + self.timeout
        consecutive_errors = 0
        while time.monotonic() < deadline:
            try:
                res = await client.get(f"{self.base_url}/history/{prompt_id}", headers=self.headers)
                res.raise_for_status()
                consecutive_errors = 0
            except httpx.RequestError as exc:
                consecutive_errors += 1
                if consecutive_errors >= 6:
                    raise RuntimeError(f"Lost connection to ComfyUI during polling: {exc}") from exc
                await asyncio.sleep(self.poll_interval)
                continue

            history = res.json().get(prompt_id)
            if history:
                st = history.get("status", {})
                if st.get("status_str") == "error" or (st.get("completed") is False and st.get("messages")):
                    raise RuntimeError(f"ComfyUI CatVTON job failed: {st}")
                outputs = history.get("outputs", {})
                for node_out in outputs.values():
                    for item in node_out.get("images", []):
                        return item
            await asyncio.sleep(self.poll_interval)
        raise TimeoutError(f"ComfyUI job {prompt_id} exceeded {self.timeout}s")

    async def download_image(self, client: httpx.AsyncClient, image_info: dict[str, Any]) -> bytes:
        res = await client.get(
            f"{self.base_url}/view",
            headers=self.headers,
            params={
                "filename": image_info["filename"],
                "subfolder": image_info.get("subfolder", ""),
                "type": image_info.get("type", "output"),
            },
        )
        res.raise_for_status()
        return res.content
