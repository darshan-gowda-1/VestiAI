"""
VestiAI External GPU Inference Worker (Google Colab T4 / Kaggle / Cloud GPU)
Runs heavy virtual try-on models (FASHN VTON v1.5 maskless pixel-space) on CUDA
and serves an authenticated HTTP API consumed by VestiAI's RemoteGPUProvider.
"""
import hmac
import os
import threading
import time
from io import BytesIO
from pathlib import Path

import torch
import uvicorn
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Response, UploadFile, status
from fashn_vton import TryOnPipeline
from PIL import Image, ImageOps

WORKER_TOKEN = os.environ.get("VESTIAI_WORKER_TOKEN", "").strip()
WEIGHTS_DIR = Path(os.environ.get("VESTIAI_WEIGHTS_DIR", "./weights"))

app = FastAPI(title="VestiAI External GPU Worker", version="1.0.0")
_gpu_lock = threading.Lock()
_pipeline = None


def _get_pipeline() -> TryOnPipeline:
    global _pipeline
    if _pipeline is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _pipeline = TryOnPipeline(weights_dir=str(WEIGHTS_DIR), device=device)
    return _pipeline


def verify_token(x_worker_token: str = Header(default="")) -> None:
    if not WORKER_TOKEN:
        return
    if not hmac.compare_digest((x_worker_token or "").strip().encode("utf-8"), WORKER_TOKEN.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Worker-Token header",
        )


def _map_category(cat: str) -> str:
    c = (cat or "jacket").lower().strip()
    if c == "dress":
        return "one-pieces"
    if c in ("trousers", "skirt"):
        return "bottoms"
    return "tops"


@app.get("/health")
def health(x_worker_token: str = Header(default="")):
    verify_token(x_worker_token)
    has_cuda = torch.cuda.is_available()
    gpu_name = torch.cuda.get_device_name(0) if has_cuda else "CPU"
    vram_gb = (
        round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2)
        if has_cuda
        else 0.0
    )
    return {
        "status": "healthy",
        "service": "vestiai-gpu-worker",
        "model": "fashn-vton-1.5",
        "device": "cuda" if has_cuda else "cpu",
        "gpu_name": gpu_name,
        "vram_gb": vram_gb,
    }


@app.post("/tryon", dependencies=[Depends(verify_token)])
def run_tryon(
    person_image: UploadFile = File(...),
    garment_image: UploadFile = File(...),
    category: str = Form("jacket"),
    resolution: str = Form("720p"),
    garment_photo_type: str = Form("flat-lay"),
    num_timesteps: int = Form(32),
    guidance_scale: float = Form(1.5),
    seed: int = Form(42),
):
    _p_opened = Image.open(BytesIO(person_image.file.read()))
    person_pil = (ImageOps.exif_transpose(_p_opened) or _p_opened).convert("RGB")
    _g_opened = Image.open(BytesIO(garment_image.file.read()))
    garment_pil = (ImageOps.exif_transpose(_g_opened) or _g_opened).convert("RGB")
    fashn_cat = _map_category(category)
    photo_type = garment_photo_type if garment_photo_type in ("model", "flat-lay") else "flat-lay"
    steps = max(16, min(num_timesteps, 50))

    start = time.monotonic()
    with _gpu_lock:
        pipe = _get_pipeline()
        with torch.inference_mode():
            result = pipe(
                person_image=person_pil,
                garment_image=garment_pil,
                category=fashn_cat,
                garment_photo_type=photo_type,
                num_samples=1,
                num_timesteps=steps,
                guidance_scale=guidance_scale,
                seed=seed,
                segmentation_free=True,
            )
    elapsed_ms = int((time.monotonic() - start) * 1000)

    out_img = result.images[0].convert("RGB")
    if resolution == "480p":
        out_img.thumbnail((720, 720), Image.Resampling.LANCZOS)

    buf = BytesIO()
    out_img.save(buf, format="JPEG", quality=95, subsampling=0)
    return Response(
        content=buf.getvalue(),
        media_type="image/jpeg",
        headers={
            "X-Model-Name": "fashn-vton-1.5",
            "X-Generation-Ms": str(elapsed_ms),
        },
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8001")))
