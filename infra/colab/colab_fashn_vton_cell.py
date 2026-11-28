"""
VestiAI Single-Cell Google Colab Launcher — FASHN VTON v1.5 (Apache-2.0, No HF Token Needed)

HOW TO USE (Zero .ipynb upload needed):
1. Open https://colab.research.google.com -> New notebook
2. Runtime -> Change runtime type -> T4 / L4 / A100 GPU
3. Paste THIS ENTIRE FILE into a single code cell (do NOT copy raw .ipynb JSON!)
4. Click Run and paste the printed Tunnel URL & Worker Token into VestiAI Studio.
"""
import hmac
import importlib
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from io import BytesIO
from pathlib import Path
from typing import Any


def _setup_colab():
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError(
            "CUDA GPU not active! In Colab: Runtime -> Change runtime type -> T4 GPU. "
            "In Kaggle: Notebook options -> Accelerator -> GPU T4 x2 (and Internet -> On)."
        )
    vram = torch.cuda.get_device_properties(0).total_memory / 1e9
    print(f"GPU Ready: {torch.cuda.get_device_name(0)} ({vram:.1f} GB VRAM)")

    base_dir = (
        Path("/kaggle/working")
        if os.path.isdir("/kaggle/working")
        else (Path("/content") if os.path.isdir("/content") else Path.cwd())
    )
    repo_dir = base_dir / "fashn-vton-1.5"
    weights_dir = repo_dir / "weights"
    if not repo_dir.exists():
        subprocess.run(
            ["git", "clone", "-q", "https://github.com/fashn-AI/fashn-vton-1.5.git", str(repo_dir)],
            check=True,
        )

    print("Installing FASHN VTON v1.5 packages...")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-q",
            "-e",
            str(repo_dir),
            "fastapi",
            "uvicorn",
            "python-multipart",
        ],
        check=True,
    )
    if not weights_dir.exists() or not any(weights_dir.iterdir()):
        subprocess.run(
            [
                sys.executable,
                str(repo_dir / "scripts" / "download_weights.py"),
                "--weights-dir",
                str(weights_dir),
            ],
            check=True,
        )
    cloudflared_bin = "/usr/local/bin/cloudflared" if os.access("/usr/local/bin", os.W_OK) else "/tmp/cloudflared"
    if not os.path.exists(cloudflared_bin):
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

    for candidate in (str(repo_dir / "src"), str(repo_dir)):
        if os.path.isdir(candidate) and candidate not in sys.path:
            sys.path.insert(0, candidate)
    importlib.invalidate_caches()
    return weights_dir


def _launch_worker(weights_dir: Path):
    import torch
    import uvicorn
    from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Response, UploadFile, status
    from fashn_vton import TryOnPipeline
    from PIL import Image, ImageOps

    import builtins

    prev_stop = getattr(builtins, "_vestiai_stop_worker", None)
    if callable(prev_stop):
        prev_stop()

    worker_token = secrets.token_urlsafe(24)
    app = FastAPI(title="VestiAI External GPU Worker", version="1.1.0")
    gpu_lock = threading.Lock()
    state: dict[str, Any] = {"pipe": None}

    def get_pipeline():
        if state["pipe"] is None:
            state["pipe"] = TryOnPipeline(weights_dir=str(weights_dir), device="cuda")
        return state["pipe"]

    def verify_token(x_worker_token: str = Header(default="")) -> None:
        if not hmac.compare_digest((x_worker_token or "").strip().encode("utf-8"), worker_token.encode("utf-8")):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid X-Worker-Token")

    @app.get("/health")
    def health(x_worker_token: str = Header(default="")):
        verify_token(x_worker_token)
        return {
            "status": "healthy",
            "service": "vestiai-gpu-worker",
            "model": "fashn-vton-1.5",
            "device": "cuda" if torch.cuda.is_available() else "cpu",
            "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
            "vram_gb": round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2),
        }

    jobs: dict[str, dict[str, Any]] = {}

    def execute_tryon(
        person_bytes: bytes,
        garment_bytes: bytes,
        category: str,
        resolution: str,
        garment_photo_type: str,
        num_timesteps: int,
        guidance_scale: float,
        seed: int,
    ) -> tuple[bytes, int]:
        c = category.lower().strip()
        fashn_cat = "one-pieces" if c == "dress" else ("bottoms" if c in ("trousers", "skirt") else "tops")
        _p_opened = Image.open(BytesIO(person_bytes))
        p_img = (ImageOps.exif_transpose(_p_opened) or _p_opened).convert("RGB")
        _g_opened = Image.open(BytesIO(garment_bytes))
        g_img = (ImageOps.exif_transpose(_g_opened) or _g_opened).convert("RGB")
        t0 = time.monotonic()
        with gpu_lock:
            pipe = get_pipeline()
            with torch.inference_mode():
                res = pipe(
                    person_image=p_img,
                    garment_image=g_img,
                    category=fashn_cat,
                    garment_photo_type=garment_photo_type if garment_photo_type in ("model", "flat-lay") else "flat-lay",
                    num_samples=1,
                    num_timesteps=max(16, min(num_timesteps, 50)),
                    guidance_scale=guidance_scale,
                    seed=seed,
                    segmentation_free=True,
                )
        out = res.images[0].convert("RGB")
        if resolution == "480p":
            out.thumbnail((720, 720), Image.Resampling.LANCZOS)
        buf = BytesIO()
        out.save(buf, format="JPEG", quality=95, subsampling=0)
        return buf.getvalue(), int((time.monotonic() - t0) * 1000)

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
        try:
            jpeg_bytes, elapsed_ms = execute_tryon(
                person_image.file.read(),
                garment_image.file.read(),
                category,
                resolution,
                garment_photo_type,
                num_timesteps,
                guidance_scale,
                seed,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(exc),
            ) from exc
        return Response(
            content=jpeg_bytes,
            media_type="image/jpeg",
            headers={"X-Model-Name": "fashn-vton-1.5", "X-Generation-Ms": str(elapsed_ms)},
        )

    @app.post("/tryon/async", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(verify_token)])
    def start_tryon_async(
        person_image: UploadFile = File(...),
        garment_image: UploadFile = File(...),
        category: str = Form("jacket"),
        resolution: str = Form("720p"),
        garment_photo_type: str = Form("flat-lay"),
        num_timesteps: int = Form(32),
        guidance_scale: float = Form(1.5),
        seed: int = Form(42),
    ):
        p_bytes = person_image.file.read()
        g_bytes = garment_image.file.read()
        job_id = secrets.token_hex(12)
        if len(jobs) > 20:
            for old_id in list(jobs.keys())[:-10]:
                jobs.pop(old_id, None)
        jobs[job_id] = {"status": "processing"}

        def _bg():
            try:
                jpeg_bytes, elapsed_ms = execute_tryon(
                    p_bytes,
                    g_bytes,
                    category,
                    resolution,
                    garment_photo_type,
                    num_timesteps,
                    guidance_scale,
                    seed,
                )
                jobs[job_id] = {
                    "status": "completed",
                    "data": jpeg_bytes,
                    "elapsed_ms": elapsed_ms,
                }
            except Exception as exc:
                jobs[job_id] = {"status": "failed", "detail": str(exc)}

        threading.Thread(target=_bg, daemon=True).start()
        return {"job_id": job_id, "status": "processing"}

    @app.get("/tryon/status/{job_id}", dependencies=[Depends(verify_token)])
    def tryon_status(job_id: str):
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
        if job["status"] == "processing":
            return {"job_id": job_id, "status": "processing"}
        if job["status"] == "failed":
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=job.get("detail") or "GPU generation failed",
            )
        return Response(
            content=job["data"],
            media_type="image/jpeg",
            headers={
                "X-Model-Name": "fashn-vton-1.5",
                "X-Generation-Ms": str(job.get("elapsed_ms") or 0),
            },
        )

    import socket
    import urllib.request

    print("Preloading FASHN VTON v1.5 onto CUDA GPU...")
    get_pipeline()

    def pick_free_port(start: int = 8001) -> int:
        for candidate in range(start, start + 50):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(("127.0.0.1", candidate)) != 0:
                    return candidate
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
        raise RuntimeError(f"Local FASHN VTON server did not start on 127.0.0.1:{listen_port}.")

    try:
        subprocess.run(["pkill", "-f", "cloudflared"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except FileNotFoundError:
        pass
    cloudflared_bin = "/usr/local/bin/cloudflared" if os.path.exists("/usr/local/bin/cloudflared") else "/tmp/cloudflared"
    proc = subprocess.Popen(
        [cloudflared_bin, "tunnel", "--url", f"http://127.0.0.1:{listen_port}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    def stop_current_worker():
        import gc
        try:
            proc.terminate()
        except Exception:
            pass
        server.should_exit = True
        server_thread.join(timeout=3.0)
        state["pipe"] = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    setattr(builtins, "_vestiai_stop_worker", stop_current_worker)

    tunnel_url = None
    t0 = time.time()
    assert proc.stdout is not None
    while time.time() - t0 < 45:
        line = proc.stdout.readline()
        if not line and proc.poll() is not None:
            break
        m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line or "")
        if m:
            tunnel_url = m.group(0)
            break

    if not tunnel_url:
        stop_current_worker()
        raise RuntimeError("Cloudflare tunnel did not start within 45s. Please re-run this cell.")

    print("=" * 64)
    print("VestiAI FASHN VTON v1.5 GPU Worker is LIVE!")
    print(f"Tunnel URL   : {tunnel_url}")
    print(f"Worker Token : {worker_token}")
    print("Paste these into VestiAI Studio -> Connect Colab GPU!")
    print("=" * 64)
    try:
        while proc.poll() is None:
            time.sleep(5)
    finally:
        stop_current_worker()


if __name__ == "__main__":
    _wdir = _setup_colab()
    _launch_worker(_wdir)
