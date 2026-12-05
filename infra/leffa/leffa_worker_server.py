"""
VestiAI External GPU Worker Server — franciszzj/Leffa + Hybrid Image-to-Video (SVD-XT)
Runs official Leffa Virtual Try-On (VITON-HD + DressCode) with DensePose,
HumanParsing + OpenPose agnostic masking (or custom mask upload),
explainability artifact export, lazy T4-friendly VRAM management, and optional SVD-XT /animate.
"""
import base64
import gc
import hmac
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from io import BytesIO
from typing import Any, Optional

import cv2
import numpy as np
import torch
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Response, UploadFile, status
from huggingface_hub import snapshot_download
from PIL import Image, ImageOps

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True,garbage_collection_threshold:0.9")

LEFFA_REPO_URL = "https://github.com/franciszzj/Leffa.git"
LEFFA_REPO_DIR = os.environ.get("LEFFA_REPO_DIR", "/tmp/leffa_repo")
LEFFA_CKPT_DIR = os.environ.get("LEFFA_CKPT_DIR", "/tmp/leffa_ckpts")
ENABLE_SVD_VIDEO = os.environ.get("ENABLE_SVD_VIDEO", "false").lower() in ("1", "true", "yes")
SVD_MODEL_ID = os.environ.get("SVD_MODEL_ID", "stabilityai/stable-video-diffusion-img2vid-xt")
WORKER_TOKEN = (os.environ.get("WORKER_TOKEN") or "").strip() or secrets.token_urlsafe(24)


def ensure_leffa_repo() -> str:
    if not os.path.isdir(os.path.join(LEFFA_REPO_DIR, "leffa")):
        subprocess.run(["git", "clone", "--depth", "1", LEFFA_REPO_URL, LEFFA_REPO_DIR], check=True)
    if LEFFA_REPO_DIR not in sys.path:
        sys.path.insert(0, LEFFA_REPO_DIR)
    return LEFFA_REPO_DIR


def ensure_leffa_checkpoints() -> str:
    need = [
        os.path.join(LEFFA_CKPT_DIR, "virtual_tryon.pth"),
        os.path.join(LEFFA_CKPT_DIR, "virtual_tryon_dc.pth"),
        os.path.join(LEFFA_CKPT_DIR, "stable-diffusion-inpainting", "unet", "config.json"),
        os.path.join(LEFFA_CKPT_DIR, "densepose", "model_final_162be9.pkl"),
        os.path.join(LEFFA_CKPT_DIR, "humanparsing", "parsing_atr.onnx"),
        os.path.join(LEFFA_CKPT_DIR, "openpose", "body_pose_model.pth"),
    ]
    if not all(os.path.exists(p) for p in need):
        snapshot_download(
            repo_id="franciszzj/Leffa",
            local_dir=LEFFA_CKPT_DIR,
            allow_patterns=[
                "virtual_tryon.pth",
                "virtual_tryon_dc.pth",
                "stable-diffusion-inpainting/*",
                "stable-diffusion-inpainting/**",
                "densepose/*",
                "densepose/**",
                "humanparsing/*",
                "openpose/*",
            ],
        )
    return LEFFA_CKPT_DIR


def _clear_cuda() -> None:
    gc.collect()
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def normalize_category(category: str) -> str:
    c = (category or "jacket").lower().strip()
    if c in ("dress", "dresses", "one-pieces", "onepiece", "gown", "overall"):
        return "dress"
    if c in ("trousers", "pants", "jeans", "bottoms", "lower_body", "lower", "shorts"):
        return "trousers"
    if c in ("skirt", "skirts"):
        return "skirt"
    if c in ("tshirt", "t-shirt", "tee"):
        return "tshirt"
    if c in ("shirt", "blouse", "top", "tops", "upper_body", "upper"):
        return "shirt"
    return "jacket"


def resolve_leffa_routing(category: str, requested_model_type: str) -> tuple[str, str]:
    """Return (model_type, vt_garment_type) for franciszzj/Leffa."""
    cat = normalize_category(category)
    if cat == "dress":
        vt_garment_type = "dresses"
        default_model = "dress_code"
    elif cat in ("trousers", "skirt"):
        vt_garment_type = "lower_body"
        default_model = "dress_code"
    else:
        vt_garment_type = "upper_body"
        default_model = "viton_hd"

    req = (requested_model_type or "auto").lower().strip()
    if req in ("viton_hd", "dress_code"):
        return req, vt_garment_type
    return default_model, vt_garment_type


def _center_crop_box(orig_w: int, orig_h: int, target_w: int = 768, target_h: int = 1024) -> tuple[int, int, int, int]:
    scale = min(target_h / orig_h, target_w / orig_w)
    new_h = max(1, int(orig_h * scale))
    new_w = max(1, int(orig_w * scale))
    top = (target_h - new_h) // 2
    left = (target_w - new_w) // 2
    return left, top, left + new_w, top + new_h


def _encode_thumb_b64(img: Image.Image, crop_box: tuple[int, int, int, int], max_dim: int = 384) -> str:
    cropped = img.crop(crop_box).convert("RGB")
    cropped.thumbnail((max_dim, max_dim), Image.Resampling.BILINEAR)
    buf = BytesIO()
    cropped.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


class LeffaWorkerEngine:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._preprocessors_ready = False
        self._densepose: Any = None
        self._parsing: Any = None
        self._openpose: Any = None
        self._active_model_type: Optional[str] = None
        self._active_inference: Any = None
        self._svd_pipe: Any = None

    def _ensure_preprocessors(self) -> None:
        if self._preprocessors_ready:
            return
        ensure_leffa_repo()
        ckpts = ensure_leffa_checkpoints()
        from leffa_utils.densepose_predictor import DensePosePredictor
        from preprocess.humanparsing.run_parsing import Parsing
        from preprocess.openpose.run_openpose import OpenPose

        self._densepose = DensePosePredictor(
            config_path=os.path.join(ckpts, "densepose", "densepose_rcnn_R_50_FPN_s1x.yaml"),
            weights_path=os.path.join(ckpts, "densepose", "model_final_162be9.pkl"),
        )
        self._parsing = Parsing(
            atr_path=os.path.join(ckpts, "humanparsing", "parsing_atr.onnx"),
            lip_path=os.path.join(ckpts, "humanparsing", "parsing_lip.onnx"),
        )
        self._openpose = OpenPose(
            body_model_path=os.path.join(ckpts, "openpose", "body_pose_model.pth"),
        )
        self._preprocessors_ready = True

    def _unload_leffa(self) -> None:
        self._active_inference = None
        self._active_model_type = None
        _clear_cuda()

    def _unload_svd(self) -> None:
        self._svd_pipe = None
        _clear_cuda()

    def _get_inference(self, model_type: str) -> Any:
        self._unload_svd()
        self._ensure_preprocessors()
        if self._active_inference is not None and self._active_model_type == model_type:
            return self._active_inference

        self._unload_leffa()
        from leffa.inference import LeffaInference
        from leffa.model import LeffaModel

        ckpt_name = "virtual_tryon_dc.pth" if model_type == "dress_code" else "virtual_tryon.pth"
        model = LeffaModel(
            pretrained_model_name_or_path=os.path.join(LEFFA_CKPT_DIR, "stable-diffusion-inpainting"),
            pretrained_model=os.path.join(LEFFA_CKPT_DIR, ckpt_name),
            dtype="float16",
        )
        self._active_inference = LeffaInference(model=model)
        self._active_model_type = model_type
        return self._active_inference

    def _get_svd_pipeline(self) -> Any:
        self._unload_leffa()
        if self._svd_pipe is not None:
            return self._svd_pipe
        from diffusers import StableVideoDiffusionPipeline

        pipe = StableVideoDiffusionPipeline.from_pretrained(
            SVD_MODEL_ID,
            torch_dtype=torch.float16,
            variant="fp16",
        )
        pipe.enable_model_cpu_offload()
        self._svd_pipe = pipe
        return self._svd_pipe

    def warmup(self, model_type: str = "viton_hd") -> None:
        with self._lock:
            self._get_inference(model_type)

    def run(
        self,
        person_bytes: bytes,
        garment_bytes: bytes,
        mask_bytes: Optional[bytes],
        category: str,
        resolution: str,
        leffa_model_type: str,
        ref_acceleration: bool,
        repaint: bool,
        preprocess_garment: bool,
        steps: int,
        scale: float,
        seed: int,
    ) -> tuple[bytes, int, str, str, dict[str, float], str, str]:
        p_open = Image.open(BytesIO(person_bytes))
        raw_p = (ImageOps.exif_transpose(p_open) or p_open).convert("RGB")
        g_open = Image.open(BytesIO(garment_bytes))
        raw_g = (ImageOps.exif_transpose(g_open) or g_open).convert("RGB")

        raw_m: Optional[Image.Image] = None
        if mask_bytes:
            m_open = Image.open(BytesIO(mask_bytes))
            raw_m = (ImageOps.exif_transpose(m_open) or m_open).convert("L")

        model_type, vt_garment_type = resolve_leffa_routing(category, leffa_model_type)
        actual_seed = seed if seed >= 0 else int(time.time()) % (2**31)
        clamped_steps = max(10, min(int(steps), 80))

        t0 = time.monotonic()
        with self._lock:
            inference = self._get_inference(model_type)
            from leffa.transform import LeffaTransform
            from leffa_utils.utils import (
                get_agnostic_mask_dc,
                get_agnostic_mask_hd,
                preprocess_garment_image,
                resize_and_center,
            )

            src_image = resize_and_center(raw_p, 768, 1024).convert("RGB")
            if preprocess_garment:
                tmp_g = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                try:
                    raw_g.save(tmp_g.name, format="PNG")
                    tmp_g.close()
                    ref_image = preprocess_garment_image(tmp_g.name)
                finally:
                    if os.path.exists(tmp_g.name):
                        os.unlink(tmp_g.name)
            else:
                ref_image = raw_g
            ref_image = resize_and_center(ref_image, 768, 1024).convert("RGB")

            t_parse_start = time.monotonic()
            if raw_m is not None:
                m_scaled = raw_m.resize(raw_p.size, Image.Resampling.NEAREST)
                mask = resize_and_center(m_scaled.convert("RGB"), 768, 1024).convert("L")
            else:
                model_parse, _ = self._parsing(src_image.resize((384, 512)))
                keypoints = self._openpose(src_image.resize((384, 512)))
                if model_type == "dress_code":
                    mask = get_agnostic_mask_dc(model_parse, keypoints, vt_garment_type)
                else:
                    mask = get_agnostic_mask_hd(model_parse, keypoints, vt_garment_type)
                mask = mask.resize((768, 1024))
            parsing_ms = round((time.monotonic() - t_parse_start) * 1000, 1)

            t_dp_start = time.monotonic()
            src_arr = np.array(src_image)
            try:
                if model_type == "dress_code":
                    iuv_arr = self._densepose.predict_iuv(src_arr)
                    seg_arr = np.concatenate([iuv_arr[:, :, 0:1]] * 3, axis=-1)
                else:
                    seg_arr = self._densepose.predict_seg(src_arr)[:, :, ::-1]
                densepose = Image.fromarray(seg_arr)
            except Exception:
                densepose = Image.fromarray(np.zeros_like(src_arr))
            densepose_ms = round((time.monotonic() - t_dp_start) * 1000, 1)

            t_diff_start = time.monotonic()
            transform = LeffaTransform()
            data = transform(
                {
                    "src_image": [src_image],
                    "ref_image": [ref_image],
                    "mask": [mask],
                    "densepose": [densepose],
                }
            )
            output = inference(
                data,
                ref_acceleration=bool(ref_acceleration),
                num_inference_steps=clamped_steps,
                guidance_scale=float(scale),
                seed=actual_seed,
                repaint=bool(repaint),
            )
            gen_image = output["generated_image"][0]
            diffusion_ms = round((time.monotonic() - t_diff_start) * 1000, 1)
            _clear_cuda()

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        if np.asarray(gen_image).max() < 2:
            raise RuntimeError("Leffa VAE produced an empty image.")

        crop_box = _center_crop_box(raw_p.width, raw_p.height, 768, 1024)
        restored = gen_image.crop(crop_box).resize(raw_p.size, Image.Resampling.LANCZOS)
        max_dim = 720 if resolution == "480p" else 1536
        restored.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        out_buf = BytesIO()
        restored.save(out_buf, format="JPEG", quality=95, subsampling=0)

        dp_b64 = _encode_thumb_b64(densepose, crop_box)
        mask_b64 = _encode_thumb_b64(mask.convert("RGB"), crop_box)
        breakdown = {
            "densepose_ms": densepose_ms,
            "parsing_ms": parsing_ms,
            "diffusion_ms": diffusion_ms,
        }
        return (
            out_buf.getvalue(),
            elapsed_ms,
            f"franciszzj-leffa-{model_type}",
            model_type,
            breakdown,
            dp_b64,
            mask_b64,
        )

    def animate(
        self,
        image_bytes: bytes,
        num_frames: int = 14,
        fps: int = 7,
        motion_bucket_id: int = 96,
    ) -> tuple[bytes, int, str]:
        if not ENABLE_SVD_VIDEO:
            raise NotImplementedError("SVD-XT video mode disabled (set ENABLE_SVD_VIDEO=true to enable)")

        img = Image.open(BytesIO(image_bytes)).convert("RGB")
        # SVD-XT runs reliably in T4 VRAM at 576x768 / 576x1024
        svd_img = img.resize((576, 768), Image.Resampling.LANCZOS)
        t0 = time.monotonic()
        with self._lock:
            pipe = self._get_svd_pipeline()
            generator = torch.manual_seed(42)
            frames = pipe(
                svd_img,
                decode_chunk_size=4,
                num_frames=max(8, min(int(num_frames), 25)),
                motion_bucket_id=max(10, min(int(motion_bucket_id), 255)),
                noise_aug_strength=0.02,
                generator=generator,
            ).frames[0]
            _clear_cuda()

        tmp_mp4 = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
        tmp_mp4.close()
        try:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]
            writer = cv2.VideoWriter(tmp_mp4.name, fourcc, max(4, min(int(fps), 24)), svd_img.size)
            for fr in frames:
                bgr = cv2.cvtColor(np.array(fr.convert("RGB")), cv2.COLOR_RGB2BGR)
                writer.write(bgr)
            writer.release()
            with open(tmp_mp4.name, "rb") as fh:
                video_bytes = fh.read()
        finally:
            if os.path.exists(tmp_mp4.name):
                os.unlink(tmp_mp4.name)

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        return video_bytes, elapsed_ms, SVD_MODEL_ID


app = FastAPI(title="VestiAI Leffa GPU Worker", version="4.0.0")
engine = LeffaWorkerEngine()
_jobs: dict[str, dict[str, Any]] = {}


def verify_token(x_worker_token: str = Header(default="")) -> None:
    if not hmac.compare_digest((x_worker_token or "").strip().encode("utf-8"), WORKER_TOKEN.encode("utf-8")):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid X-Worker-Token")


@app.get("/health")
def health(x_worker_token: str = Header(default="")) -> dict[str, Any]:
    verify_token(x_worker_token)
    has_cuda = torch.cuda.is_available()
    return {
        "status": "healthy",
        "service": "vestiai-leffa-worker",
        "engine": "franciszzj-leffa",
        "model": "franciszzj-leffa",
        "video_i2v_enabled": ENABLE_SVD_VIDEO,
        "device": "cuda" if has_cuda else "cpu",
        "gpu_name": torch.cuda.get_device_name(0) if has_cuda else "CPU",
        "vram_gb": round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2) if has_cuda else 0.0,
    }


@app.post("/tryon", dependencies=[Depends(verify_token)])
def tryon_sync(
    person_image: UploadFile = File(...),
    garment_image: UploadFile = File(...),
    mask_image: Optional[UploadFile] = File(None),
    category: str = Form("jacket"),
    resolution: str = Form("720p"),
    leffa_model_type: str = Form("auto"),
    ref_acceleration: bool = Form(False),
    repaint: bool = Form(False),
    preprocess_garment: bool = Form(False),
    steps: int = Form(35),
    scale: float = Form(2.5),
    seed: int = Form(42),
) -> Response:
    try:
        m_bytes = mask_image.file.read() if mask_image is not None else None
        jpeg_bytes, elapsed_ms, model_name, variant, breakdown, dp_b64, mask_b64 = engine.run(
            person_image.file.read(),
            garment_image.file.read(),
            m_bytes,
            category,
            resolution,
            leffa_model_type,
            ref_acceleration,
            repaint,
            preprocess_garment,
            steps,
            scale,
            seed,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc
    return Response(
        content=jpeg_bytes,
        media_type="image/jpeg",
        headers={
            "X-Model-Name": model_name,
            "X-Generation-Ms": str(elapsed_ms),
            "X-Leffa-Variant": variant,
            "X-Inference-Breakdown": json.dumps(breakdown),
            "X-DensePose-B64": dp_b64,
            "X-Mask-B64": mask_b64,
        },
    )


@app.post("/tryon/async", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(verify_token)])
def tryon_async(
    person_image: UploadFile = File(...),
    garment_image: UploadFile = File(...),
    mask_image: Optional[UploadFile] = File(None),
    category: str = Form("jacket"),
    resolution: str = Form("720p"),
    leffa_model_type: str = Form("auto"),
    ref_acceleration: bool = Form(False),
    repaint: bool = Form(False),
    preprocess_garment: bool = Form(False),
    steps: int = Form(35),
    scale: float = Form(2.5),
    seed: int = Form(42),
) -> dict[str, str]:
    p_bytes = person_image.file.read()
    g_bytes = garment_image.file.read()
    m_bytes = mask_image.file.read() if mask_image is not None else None
    job_id = secrets.token_hex(12)
    if len(_jobs) > 20:
        for old_id in list(_jobs.keys())[:-10]:
            _jobs.pop(old_id, None)
    _jobs[job_id] = {"status": "processing"}

    def _bg() -> None:
        try:
            jpeg_bytes, elapsed_ms, model_name, variant, breakdown, dp_b64, mask_b64 = engine.run(
                p_bytes,
                g_bytes,
                m_bytes,
                category,
                resolution,
                leffa_model_type,
                ref_acceleration,
                repaint,
                preprocess_garment,
                steps,
                scale,
                seed,
            )
            _jobs[job_id] = {
                "status": "completed",
                "data": jpeg_bytes,
                "elapsed_ms": elapsed_ms,
                "model_name": model_name,
                "variant": variant,
                "breakdown": breakdown,
                "dp_b64": dp_b64,
                "mask_b64": mask_b64,
            }
        except Exception as exc:
            _jobs[job_id] = {"status": "failed", "detail": f"{type(exc).__name__}: {exc}"}

    threading.Thread(target=_bg, daemon=True).start()
    return {"job_id": job_id, "status": "processing"}


@app.get("/tryon/status/{job_id}", dependencies=[Depends(verify_token)])
def tryon_status(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] == "processing":
        return {"job_id": job_id, "status": "processing"}
    if job["status"] == "failed":
        raise HTTPException(status_code=500, detail=job.get("detail") or "Leffa generation failed")
    return Response(
        content=job["data"],
        media_type="image/jpeg",
        headers={
            "X-Model-Name": str(job.get("model_name") or "franciszzj-leffa"),
            "X-Generation-Ms": str(job.get("elapsed_ms") or 0),
            "X-Leffa-Variant": str(job.get("variant") or "viton_hd"),
            "X-Inference-Breakdown": json.dumps(job.get("breakdown") or {}),
            "X-DensePose-B64": str(job.get("dp_b64") or ""),
            "X-Mask-B64": str(job.get("mask_b64") or ""),
        },
    )


@app.post("/animate", dependencies=[Depends(verify_token)])
def animate_result(
    image: UploadFile = File(...),
    motion_style: str = Form("runway"),
    num_frames: int = Form(14),
    fps: int = Form(7),
    motion_bucket_id: int = Form(96),
) -> Response:
    try:
        video_bytes, elapsed_ms, model_lbl = engine.animate(
            image.file.read(),
            num_frames=num_frames,
            fps=fps,
            motion_bucket_id=motion_bucket_id,
        )
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc
    return Response(
        content=video_bytes,
        media_type="video/mp4",
        headers={"X-Video-Model": model_lbl, "X-Generation-Ms": str(elapsed_ms)},
    )


if __name__ == "__main__":
    import uvicorn

    engine.warmup("viton_hd")
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8001")))
