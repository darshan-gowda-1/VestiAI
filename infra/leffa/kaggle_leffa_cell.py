"""
VestiAI Single-Cell Kaggle & Google Colab Launcher — franciszzj/Leffa + Optional SVD-XT I2V
Runs official Leffa Virtual Try-On (VITON-HD + DressCode, DensePose,
HumanParsing + OpenPose agnostic masking) inside an isolated Python
subprocess over a Cloudflare Tunnel.

HOW TO USE (Kaggle or Google Colab):
1. Kaggle: Right panel -> Notebook options -> Accelerator -> GPU T4 x2, Internet -> On.
   Colab : Runtime -> Change runtime type -> T4 GPU.
2. Paste THIS ENTIRE FILE into a single code cell and Run.
3. Paste the printed Tunnel URL & Worker Token into VestiAI Studio -> Connect GPU.
"""
import base64
import gc
import hmac
import importlib
import json
import linecache
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from io import BytesIO
from typing import Any, Optional

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True,garbage_collection_threshold:0.9")
if os.path.isdir("/kaggle/working"):
    os.environ.setdefault("HF_HOME", "/tmp/hf_cache")


def _setup_environment() -> None:
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError(
            "\n" + "=" * 72 + "\n"
            "CUDA GPU IS NOT ACTIVE!\n"
            "• In Kaggle: Right panel -> 'Notebook options' -> 'Accelerator' -> 'GPU T4 x2' (and 'Internet' -> 'On').\n"
            "• In Colab : Top menu -> 'Runtime' -> 'Change runtime type' -> 'T4 GPU' -> Save.\n"
            "Then run this cell again."
            "\n" + "=" * 72
        )
    vram = torch.cuda.get_device_properties(0).total_memory / 1e9
    print(f"GPU Ready: {torch.cuda.get_device_name(0)} ({vram:.1f} GB VRAM)", flush=True)

    leffa_repo_dir = "/tmp/leffa_repo"
    if not os.path.isdir(os.path.join(leffa_repo_dir, "leffa")):
        print("Cloning franciszzj/Leffa repository...", flush=True)
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/franciszzj/Leffa.git", leffa_repo_dir], check=True)

    check_cmd = [
        sys.executable,
        "-c",
        (
            "import sys; sys.path.insert(0, '/tmp/leffa_repo'); "
            "import torch, diffusers, accelerate, transformers, einops, fvcore, omegaconf, "
            "onnxruntime, cv2, numpy, scipy, skimage, timm, fastapi, uvicorn, multipart, huggingface_hub, av; "
            "from leffa.model import LeffaModel; from leffa.inference import LeffaInference; "
            "from leffa_utils.densepose_predictor import DensePosePredictor"
        ),
    ]
    if subprocess.run(check_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
        print("Installing franciszzj/Leffa dependencies (~90s)...", flush=True)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "-q",
                "-U",
                "diffusers>=0.30.0",
                "accelerate>=0.34.0",
                "transformers>=4.44.0",
                "einops",
                "fvcore",
                "omegaconf",
                "onnxruntime",
                "pycocotools",
                "scikit-image",
                "scipy",
                "timm",
                "huggingface_hub",
                "fastapi",
                "uvicorn",
                "python-multipart",
                "av",
            ],
            check=True,
        )
        subprocess.run(check_cmd, check=True)

    cloudflared_bin = "/usr/local/bin/cloudflared" if os.access("/usr/local/bin", os.W_OK) else "/tmp/cloudflared"
    if not os.path.exists(cloudflared_bin):
        print("Downloading cloudflared tunnel binary...", flush=True)
        subprocess.run(
            [
                "curl",
                "-sL",
                "--output",
                cloudflared_bin,
                "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
            ],
            check=True,
        )
        subprocess.run(["chmod", "+x", cloudflared_bin], check=True)
    importlib.invalidate_caches()


def _launch_worker() -> None:
    leffa_repo_dir = "/tmp/leffa_repo"
    leffa_ckpt_dir = "/tmp/leffa_ckpts"
    if not os.path.isdir(os.path.join(leffa_repo_dir, "leffa")):
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/franciszzj/Leffa.git", leffa_repo_dir], check=True)
    if leffa_repo_dir not in sys.path:
        sys.path.insert(0, leffa_repo_dir)

    import cv2
    import numpy as np
    import torch
    import uvicorn
    from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Response, UploadFile, status
    from huggingface_hub import snapshot_download
    from leffa.inference import LeffaInference
    from leffa.model import LeffaModel
    from leffa.transform import LeffaTransform
    from leffa_utils.densepose_predictor import DensePosePredictor
    from leffa_utils.utils import (
        get_agnostic_mask_dc,
        get_agnostic_mask_hd,
        preprocess_garment_image,
        resize_and_center,
    )
    from PIL import Image, ImageOps
    from preprocess.humanparsing.run_parsing import Parsing
    from preprocess.openpose.run_openpose import OpenPose

    worker_token = secrets.token_urlsafe(24)

    def ensure_checkpoints() -> str:
        needed = [
            os.path.join(leffa_ckpt_dir, "virtual_tryon.pth"),
            os.path.join(leffa_ckpt_dir, "virtual_tryon_dc.pth"),
            os.path.join(leffa_ckpt_dir, "stable-diffusion-inpainting", "unet", "config.json"),
            os.path.join(leffa_ckpt_dir, "densepose", "model_final_162be9.pkl"),
            os.path.join(leffa_ckpt_dir, "humanparsing", "parsing_atr.onnx"),
            os.path.join(leffa_ckpt_dir, "openpose", "body_pose_model.pth"),
        ]
        if not all(os.path.exists(p) for p in needed):
            print("Downloading franciszzj/Leffa checkpoints from Hugging Face...", flush=True)
            snapshot_download(
                repo_id="franciszzj/Leffa",
                local_dir=leffa_ckpt_dir,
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
        return leffa_ckpt_dir

    def clear_cuda() -> None:
        gc.collect()
        gc.collect()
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

    def resolve_routing(category: str, requested_model_type: str) -> tuple[str, str]:
        cat = normalize_category(category)
        if cat == "dress":
            vt_garment_type, default_model = "dresses", "dress_code"
        elif cat in ("trousers", "skirt"):
            vt_garment_type, default_model = "lower_body", "dress_code"
        else:
            vt_garment_type, default_model = "upper_body", "viton_hd"
        req = (requested_model_type or "auto").lower().strip()
        return (req, vt_garment_type) if req in ("viton_hd", "dress_code") else (default_model, vt_garment_type)

    def center_crop_box(orig_w: int, orig_h: int) -> tuple[int, int, int, int]:
        scale = min(1024 / orig_h, 768 / orig_w)
        new_h = max(1, int(orig_h * scale))
        new_w = max(1, int(orig_w * scale))
        top = (1024 - new_h) // 2
        left = (768 - new_w) // 2
        return left, top, left + new_w, top + new_h

    enable_svd_video = os.environ.get("ENABLE_SVD_VIDEO", "false").lower() in ("1", "true", "yes")
    svd_model_id = os.environ.get("SVD_MODEL_ID", "stabilityai/stable-video-diffusion-img2vid-xt")
    app = FastAPI(title="VestiAI Leffa GPU Worker", version="4.0.0")
    gpu_lock = threading.Lock()
    state: dict[str, Any] = {
        "densepose": None,
        "parsing": None,
        "openpose": None,
        "model_type": None,
        "inference": None,
        "svd_pipe": None,
    }
    jobs: dict[str, dict[str, Any]] = {}

    def encode_thumb_b64(img: Image.Image, crop_box: tuple[int, int, int, int]) -> str:
        cropped = img.crop(crop_box).convert("RGB")
        cropped.thumbnail((384, 384), Image.Resampling.BILINEAR)
        buf = BytesIO()
        cropped.save(buf, format="PNG", optimize=True)
        return base64.b64encode(buf.getvalue()).decode("ascii")

    def get_inference(model_type: str):
        state["svd_pipe"] = None
        ckpts = ensure_checkpoints()
        if state["densepose"] is None:
            print("Loading DensePose, HumanParsing & OpenPose preprocessors...", flush=True)
            state["densepose"] = DensePosePredictor(
                config_path=os.path.join(ckpts, "densepose", "densepose_rcnn_R_50_FPN_s1x.yaml"),
                weights_path=os.path.join(ckpts, "densepose", "model_final_162be9.pkl"),
            )
            state["parsing"] = Parsing(
                atr_path=os.path.join(ckpts, "humanparsing", "parsing_atr.onnx"),
                lip_path=os.path.join(ckpts, "humanparsing", "parsing_lip.onnx"),
            )
            state["openpose"] = OpenPose(
                body_model_path=os.path.join(ckpts, "openpose", "body_pose_model.pth"),
            )
        if state["inference"] is None or state["model_type"] != model_type:
            state["inference"] = None
            state["model_type"] = None
            clear_cuda()
            ckpt_name = "virtual_tryon_dc.pth" if model_type == "dress_code" else "virtual_tryon.pth"
            print(f"Loading Leffa {model_type} ({ckpt_name}) into GPU VRAM...", flush=True)
            model = LeffaModel(
                pretrained_model_name_or_path=os.path.join(ckpts, "stable-diffusion-inpainting"),
                pretrained_model=os.path.join(ckpts, ckpt_name),
                dtype="float16",
            )
            state["inference"] = LeffaInference(model=model)
            state["model_type"] = model_type
            print(f"Leffa {model_type} ready.", flush=True)
        return state["inference"]

    def verify_token(x_worker_token: str = Header(default="")) -> None:
        if not hmac.compare_digest((x_worker_token or "").strip().encode("utf-8"), worker_token.encode("utf-8")):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid X-Worker-Token")

    def execute_tryon(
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
        raw_m = None
        if mask_bytes:
            m_open = Image.open(BytesIO(mask_bytes))
            raw_m = (ImageOps.exif_transpose(m_open) or m_open).convert("L")

        model_type, vt_garment_type = resolve_routing(category, leffa_model_type)
        actual_seed = seed if seed >= 0 else int(time.time()) % (2**31)

        t0 = time.monotonic()
        with gpu_lock:
            inference = get_inference(model_type)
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

            t_parse = time.monotonic()
            if raw_m is not None:
                m_scaled = raw_m.resize(raw_p.size, Image.Resampling.NEAREST)
                mask = resize_and_center(m_scaled.convert("RGB"), 768, 1024).convert("L")
            else:
                model_parse, _ = state["parsing"](src_image.resize((384, 512)))
                keypoints = state["openpose"](src_image.resize((384, 512)))
                if model_type == "dress_code":
                    mask = get_agnostic_mask_dc(model_parse, keypoints, vt_garment_type)
                else:
                    mask = get_agnostic_mask_hd(model_parse, keypoints, vt_garment_type)
                mask = mask.resize((768, 1024))
            parsing_ms = round((time.monotonic() - t_parse) * 1000, 1)

            t_dp = time.monotonic()
            src_arr = np.array(src_image)
            try:
                if model_type == "dress_code":
                    iuv_arr = state["densepose"].predict_iuv(src_arr)
                    seg_arr = np.concatenate([iuv_arr[:, :, 0:1]] * 3, axis=-1)
                else:
                    seg_arr = state["densepose"].predict_seg(src_arr)[:, :, ::-1]
                densepose = Image.fromarray(seg_arr)
            except Exception:
                densepose = Image.fromarray(np.zeros_like(src_arr))
            densepose_ms = round((time.monotonic() - t_dp) * 1000, 1)

            t_diff = time.monotonic()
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
                num_inference_steps=max(10, min(int(steps), 80)),
                guidance_scale=float(scale),
                seed=actual_seed,
                repaint=bool(repaint),
            )
            gen_image = output["generated_image"][0]
            diffusion_ms = round((time.monotonic() - t_diff) * 1000, 1)
            clear_cuda()

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        if np.asarray(gen_image).max() < 2:
            raise RuntimeError("Leffa VAE produced an empty image.")

        crop_box = center_crop_box(raw_p.width, raw_p.height)
        restored = gen_image.crop(crop_box).resize(raw_p.size, Image.Resampling.LANCZOS)
        restored.thumbnail((720, 720) if resolution == "480p" else (1536, 1536), Image.Resampling.LANCZOS)
        buf = BytesIO()
        restored.save(buf, format="JPEG", quality=95, subsampling=0)
        dp_b64 = encode_thumb_b64(densepose, crop_box)
        mask_b64 = encode_thumb_b64(mask.convert("RGB"), crop_box)
        breakdown = {"densepose_ms": densepose_ms, "parsing_ms": parsing_ms, "diffusion_ms": diffusion_ms}
        return buf.getvalue(), elapsed_ms, f"franciszzj-leffa-{model_type}", model_type, breakdown, dp_b64, mask_b64

    @app.get("/health")
    def health(x_worker_token: str = Header(default="")):
        verify_token(x_worker_token)
        return {
            "status": "healthy",
            "service": "vestiai-leffa-worker",
            "engine": "franciszzj-leffa",
            "model": "franciszzj-leffa",
            "video_i2v_enabled": enable_svd_video,
            "device": "cuda",
            "gpu_name": torch.cuda.get_device_name(0),
            "vram_gb": round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2),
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
    ):
        try:
            m_bytes = mask_image.file.read() if mask_image is not None else None
            jpeg_bytes, elapsed_ms, model_name, variant, breakdown, dp_b64, mask_b64 = execute_tryon(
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
    ):
        p_bytes = person_image.file.read()
        g_bytes = garment_image.file.read()
        m_bytes = mask_image.file.read() if mask_image is not None else None
        job_id = secrets.token_hex(12)
        if len(jobs) > 20:
            for old_id in list(jobs.keys())[:-10]:
                jobs.pop(old_id, None)
        jobs[job_id] = {"status": "processing"}

        def _bg():
            try:
                jpeg_bytes, elapsed_ms, model_name, variant, breakdown, dp_b64, mask_b64 = execute_tryon(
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
                jobs[job_id] = {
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
                jobs[job_id] = {"status": "failed", "detail": f"{type(exc).__name__}: {exc}"}

        threading.Thread(target=_bg, daemon=True).start()
        return {"job_id": job_id, "status": "processing"}

    @app.get("/tryon/status/{job_id}", dependencies=[Depends(verify_token)])
    def tryon_status(job_id: str):
        job = jobs.get(job_id)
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
    ):
        if not enable_svd_video:
            raise HTTPException(status_code=501, detail="SVD-XT disabled; set ENABLE_SVD_VIDEO=true to enable GPU I2V")
        from diffusers import StableVideoDiffusionPipeline

        raw = Image.open(BytesIO(image.file.read())).convert("RGB").resize((576, 768), Image.Resampling.LANCZOS)
        t0 = time.monotonic()
        with gpu_lock:
            state["inference"] = None
            state["model_type"] = None
            clear_cuda()
            if state["svd_pipe"] is None:
                pipe = StableVideoDiffusionPipeline.from_pretrained(svd_model_id, torch_dtype=torch.float16, variant="fp16")
                pipe.enable_model_cpu_offload()
                state["svd_pipe"] = pipe
            frames = state["svd_pipe"](
                raw,
                decode_chunk_size=4,
                num_frames=max(8, min(int(num_frames), 25)),
                motion_bucket_id=max(10, min(int(motion_bucket_id), 255)),
                noise_aug_strength=0.02,
                generator=torch.manual_seed(42),
            ).frames[0]
            clear_cuda()
        tmp_mp4 = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
        tmp_mp4.close()
        try:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]
            writer = cv2.VideoWriter(tmp_mp4.name, fourcc, max(4, min(int(fps), 24)), raw.size)
            for fr in frames:
                writer.write(cv2.cvtColor(np.array(fr.convert("RGB")), cv2.COLOR_RGB2BGR))
            writer.release()
            with open(tmp_mp4.name, "rb") as fh:
                v_bytes = fh.read()
        finally:
            if os.path.exists(tmp_mp4.name):
                os.unlink(tmp_mp4.name)
        return Response(
            content=v_bytes,
            media_type="video/mp4",
            headers={"X-Video-Model": svd_model_id, "X-Generation-Ms": str(int((time.monotonic() - t0) * 1000))},
        )

    get_inference("viton_hd")

    def pick_free_port(start: int = 8001) -> int:
        for port in range(start, start + 50):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(("127.0.0.1", port)) != 0:
                    return port
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            return int(s.getsockname()[1])

    listen_port = pick_free_port(8001)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=listen_port, log_level="warning"))
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    ready = False
    for _ in range(30):
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{listen_port}/health",
                headers={"X-Worker-Token": worker_token},
            )
            with urllib.request.urlopen(req, timeout=2) as resp:
                if resp.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(0.5)
    if not ready:
        server.should_exit = True
        raise RuntimeError(f"Leffa server failed to start on 127.0.0.1:{listen_port}.")

    try:
        subprocess.run(["pkill", "-f", "cloudflared"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except FileNotFoundError:
        pass
    cloudflared_bin = "/usr/local/bin/cloudflared" if os.path.exists("/usr/local/bin/cloudflared") else "/tmp/cloudflared"
    cf_proc = subprocess.Popen(
        [cloudflared_bin, "tunnel", "--url", f"http://127.0.0.1:{listen_port}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    tunnel_url = None
    edge_ready = False
    t0 = time.time()
    assert cf_proc.stdout is not None
    while time.time() - t0 < 45:
        line = cf_proc.stdout.readline()
        if not line and cf_proc.poll() is not None:
            break
        if not tunnel_url:
            m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line or "")
            if m:
                tunnel_url = m.group(0)
                continue
        if "Registered tunnel connection" in (line or ""):
            edge_ready = True
            break

    if not tunnel_url:
        cf_proc.terminate()
        server.should_exit = True
        raise RuntimeError("Cloudflare tunnel did not start within 45s. Please re-run this cell.")

    # Drain cloudflared stdout in background so the OS pipe buffer never fills and blocks the tunnel.
    def _drain_cf_logs() -> None:
        if cf_proc.stdout is None:
            return
        for _ in cf_proc.stdout:
            pass

    threading.Thread(target=_drain_cf_logs, daemon=True).start()
    if not edge_ready:
        time.sleep(3.0)

    print("=" * 68, flush=True)
    print("VestiAI franciszzj/Leffa GPU Worker is LIVE!", flush=True)
    print(f"Tunnel URL   : {tunnel_url}", flush=True)
    print(f"Worker Token : {worker_token}", flush=True)
    print("Paste these into VestiAI Studio -> Connect GPU!", flush=True)
    print("=" * 68, flush=True)
    try:
        while cf_proc.poll() is None:
            time.sleep(5)
    finally:
        cf_proc.terminate()
        server.should_exit = True
        server_thread.join(timeout=3.0)
        clear_cuda()


def _resolve_self_source() -> str | None:
    for candidate in (globals().get("__file__"), _launch_worker.__code__.co_filename):
        if candidate and os.path.isfile(candidate):
            try:
                with open(candidate, "r", encoding="utf-8") as fh:
                    return fh.read()
            except OSError:
                pass
    lines = linecache.getlines(_launch_worker.__code__.co_filename)
    return "".join(lines) if lines else None


def _run_in_clean_subprocess() -> None:
    import builtins

    prev_stop = getattr(builtins, "_vestiai_stop_worker", None)
    if callable(prev_stop):
        try:
            prev_stop()
        except Exception:
            pass

    source = _resolve_self_source()
    if not source:
        _launch_worker()
        return

    worker_file = os.path.join(tempfile.gettempdir(), "vestiai_leffa_worker.py")
    with open(worker_file, "w", encoding="utf-8") as fh:
        fh.write(source)

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    popen_kwargs: dict[str, Any] = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "bufsize": 1,
        "env": env,
    }
    if os.name == "posix":
        popen_kwargs["start_new_session"] = True

    proc = subprocess.Popen([sys.executable, "-u", worker_file, "--worker"], **popen_kwargs)
    killpg = getattr(os, "killpg", None)
    getpgid = getattr(os, "getpgid", None)

    def stop_subprocess() -> None:
        try:
            if proc.poll() is None:
                if os.name == "posix" and killpg is not None and getpgid is not None:
                    try:
                        killpg(getpgid(proc.pid), signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                else:
                    proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    if os.name == "posix" and killpg is not None and getpgid is not None:
                        try:
                            killpg(getpgid(proc.pid), signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    else:
                        proc.kill()
        except Exception:
            pass
        try:
            subprocess.run(["pkill", "-f", "cloudflared"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        except Exception:
            pass

    setattr(builtins, "_vestiai_stop_worker", stop_subprocess)

    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line, end="", flush=True)
        exit_code = proc.wait()
        if exit_code not in (0, -signal.SIGTERM, -signal.SIGINT):
            raise RuntimeError(f"Leffa worker exited with code {exit_code}.")
    except KeyboardInterrupt:
        print("\nStopping Leffa GPU worker...")
    finally:
        stop_subprocess()


if __name__ == "__main__":
    if "--worker" in sys.argv:
        _launch_worker()
    else:
        _setup_environment()
        _run_in_clean_subprocess()
