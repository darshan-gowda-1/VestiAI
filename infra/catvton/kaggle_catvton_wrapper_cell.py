"""
VestiAI Single-Cell Kaggle & Google Colab Launcher — chflame163/ComfyUI_CatVTON_Wrapper
Runs exact CatVTONPipeline (stable-diffusion-v1-5/stable-diffusion-inpainting +
stabilityai/sd-vae-ft-mse + zhengchong/CatVTON mix-48k-1024 + SkipAttnProcessor)
inside an isolated Python subprocess over a Cloudflare Tunnel.

HOW TO USE (Kaggle or Google Colab):
1. Kaggle: Right panel -> Notebook options -> Accelerator -> GPU T4 x2, Internet -> On.
   Colab : Runtime -> Change runtime type -> T4 GPU.
2. Paste THIS ENTIRE FILE into a single code cell and Run.
3. Paste the printed Tunnel URL & Worker Token into VestiAI Studio -> Connect GPU.
"""
import gc
import hmac
import importlib
import inspect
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

    check_cmd = [
        sys.executable,
        "-c",
        (
            "import torch, diffusers, accelerate, transformers, scipy, cv2, numpy, "
            "fashn_human_parser, fastapi, uvicorn, multipart, huggingface_hub; "
            "from diffusers import AutoencoderKL, DDIMScheduler, UNet2DConditionModel; "
            "from diffusers.image_processor import VaeImageProcessor"
        ),
    ]
    if subprocess.run(check_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
        print("Installing ComfyUI_CatVTON_Wrapper packages (~60s)...", flush=True)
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
                "scipy",
                "huggingface_hub",
                "fashn-human-parser",
                "fastapi",
                "uvicorn",
                "python-multipart",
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
    import cv2
    import numpy as np
    import scipy.ndimage
    import torch
    import uvicorn
    from accelerate import load_checkpoint_in_model
    from diffusers import AutoencoderKL, DDIMScheduler, UNet2DConditionModel
    from diffusers.image_processor import VaeImageProcessor
    from diffusers.utils.torch_utils import randn_tensor
    from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Response, UploadFile, status
    from fashn_human_parser import FashnHumanParser
    from huggingface_hub import snapshot_download
    from PIL import Image, ImageOps
    from torch.nn import functional as F
    from torchvision.transforms.functional import to_pil_image, to_tensor

    base_repo = "stable-diffusion-v1-5/stable-diffusion-inpainting"
    vae_repo = "stabilityai/sd-vae-ft-mse"
    attn_repo = "zhengchong/CatVTON"
    worker_token = secrets.token_urlsafe(24)

    class SkipAttnProcessor(torch.nn.Module):
        def __init__(self, *args, **kwargs) -> None:
            super().__init__()

        def __call__(self, attn, hidden_states, encoder_hidden_states=None, attention_mask=None, temb=None):
            return hidden_states

    class AttnProcessor2_0(torch.nn.Module):
        def __init__(self, hidden_size=None, cross_attention_dim=None, **kwargs):
            super().__init__()

        def __call__(self, attn, hidden_states, encoder_hidden_states=None, attention_mask=None, temb=None, *a, **kw):
            residual = hidden_states
            if attn.spatial_norm is not None:
                hidden_states = attn.spatial_norm(hidden_states, temb)
            ndim = hidden_states.ndim
            c, h, w = 0, 0, 0
            if ndim == 4:
                b, c, h, w = hidden_states.shape
                hidden_states = hidden_states.view(b, c, h * w).transpose(1, 2)
            b, seq_len, _ = hidden_states.shape if encoder_hidden_states is None else encoder_hidden_states.shape
            if attention_mask is not None:
                attention_mask = attn.prepare_attention_mask(attention_mask, seq_len, b)
                attention_mask = attention_mask.view(b, attn.heads, -1, attention_mask.shape[-1])
            if attn.group_norm is not None:
                hidden_states = attn.group_norm(hidden_states.transpose(1, 2)).transpose(1, 2)
            q = attn.to_q(hidden_states)
            enc = hidden_states if encoder_hidden_states is None else (
                attn.norm_encoder_hidden_states(encoder_hidden_states) if attn.norm_cross else encoder_hidden_states
            )
            k = attn.to_k(enc)
            v = attn.to_v(enc)
            head_dim = k.shape[-1] // attn.heads
            q = q.view(b, -1, attn.heads, head_dim).transpose(1, 2)
            k = k.view(b, -1, attn.heads, head_dim).transpose(1, 2)
            v = v.view(b, -1, attn.heads, head_dim).transpose(1, 2)
            hs = F.scaled_dot_product_attention(q, k, v, attn_mask=attention_mask, dropout_p=0.0, is_causal=False)
            hs = hs.transpose(1, 2).reshape(b, -1, attn.heads * head_dim).to(q.dtype)
            hs = attn.to_out[1](attn.to_out[0](hs))
            if ndim == 4:
                hs = hs.transpose(-1, -2).reshape(b, c, h, w)
            if attn.residual_connection:
                hs = hs + residual
            return hs / attn.rescale_output_factor

    def init_adapter(unet):
        procs = {}
        for name in unet.attn_processors.keys():
            cross_dim = None if name.endswith("attn1.processor") else unet.config.cross_attention_dim
            if name.startswith("mid_block"):
                hidden_size = unet.config.block_out_channels[-1]
            elif name.startswith("up_blocks"):
                hidden_size = list(reversed(unet.config.block_out_channels))[int(name[len("up_blocks.")])]
            else:
                hidden_size = unet.config.block_out_channels[int(name[len("down_blocks.")])]
            procs[name] = (AttnProcessor2_0 if cross_dim is None else SkipAttnProcessor)(
                hidden_size=hidden_size, cross_attention_dim=cross_dim
            )
        unet.set_attn_processor(procs)
        attn_mods = torch.nn.ModuleList()
        for mod_name, param in unet.named_modules():
            if "attn1" in mod_name:
                attn_mods.append(param)
        return attn_mods

    def prep_img(im: Image.Image) -> torch.Tensor:
        arr = np.array(im.convert("RGB"))[None, :].transpose(0, 3, 1, 2)
        return torch.from_numpy(arr).to(dtype=torch.float32) / 127.5 - 1.0

    def prep_mask(im: Image.Image) -> torch.Tensor:
        arr = np.array(im.convert("L"))[None, None, :].astype(np.float32) / 255.0
        arr[arr < 0.5] = 0.0
        arr[arr >= 0.5] = 1.0
        return torch.from_numpy(arr)

    def pad_image(im: Image.Image, size: tuple[int, int]):
        w, h = im.size
        tw, th = size
        if w / h < tw / th:
            nh = th
            nw = max(1, w * th // h)
        else:
            nw = tw
            nh = max(1, h * tw // w)
        resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", size, color="#FFFFFF")
        px, py = (tw - nw) // 2, (th - nh) // 2
        canvas.paste(resized, (px, py))
        return canvas, (px, py, px + nw, py + nh)

    def restore_image(im: Image.Image, orig_size: tuple[int, int], bbox: tuple[int, int, int, int]) -> Image.Image:
        return im.crop(bbox).resize(orig_size, Image.Resampling.LANCZOS)

    def expand_mask(mask: torch.Tensor, grow: int) -> torch.Tensor:
        if grow == 0:
            return mask
        kernel = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=np.uint8)
        growmask = mask.reshape((-1, mask.shape[-2], mask.shape[-1]))
        out = []
        for m in growmask:
            arr = m.numpy().copy()
            for _ in range(abs(grow)):
                arr = scipy.ndimage.grey_erosion(arr, footprint=kernel) if grow < 0 else scipy.ndimage.grey_dilation(arr, footprint=kernel)
            out.append(torch.from_numpy(arr).unsqueeze(0))
        return torch.cat(out, dim=0)

    class CatVTONPipe:
        def __init__(self, weight_dtype: torch.dtype):
            self.device = "cuda"
            self.weight_dtype = weight_dtype
            print(f"Loading ComfyUI_CatVTON_Wrapper ({weight_dtype}) weights...", flush=True)
            self.scheduler = DDIMScheduler.from_pretrained(base_repo, subfolder="scheduler")
            self.vae = AutoencoderKL.from_pretrained(vae_repo).to(self.device, dtype=weight_dtype)
            self.unet = UNet2DConditionModel.from_pretrained(base_repo, subfolder="unet").to(
                self.device, dtype=weight_dtype
            )
            init_adapter(self.unet)
            attn_mods = torch.nn.ModuleList()
            for mod_name, param in self.unet.named_modules():
                if "attn1" in mod_name:
                    attn_mods.append(param)
            repo_dir = snapshot_download(repo_id=attn_repo)
            load_checkpoint_in_model(attn_mods, os.path.join(repo_dir, "mix-48k-1024", "attention"))
            torch.set_float32_matmul_precision("high")
            torch.backends.cuda.matmul.allow_tf32 = True
            print("CatVTON models loaded into GPU VRAM cleanly.", flush=True)

        @torch.no_grad()
        def __call__(self, person_img, garment_img, mask_img, steps: int, cfg: float, generator) -> Image.Image:
            p_t = prep_img(person_img).to(self.device, dtype=self.weight_dtype)
            g_t = prep_img(garment_img).to(self.device, dtype=self.weight_dtype)
            m_t = prep_mask(mask_img).to(self.device, dtype=self.weight_dtype)
            masked_p = p_t * (m_t < 0.5)

            p_lat = self.vae.encode(masked_p.to(dtype=self.vae.dtype)).latent_dist.sample() * self.vae.config.scaling_factor
            g_lat = self.vae.encode(g_t.to(dtype=self.vae.dtype)).latent_dist.sample() * self.vae.config.scaling_factor
            m_lat = F.interpolate(m_t, size=p_lat.shape[-2:], mode="nearest")
            del p_t, g_t, m_t

            cond_cat = torch.cat([p_lat, g_lat], dim=-2)
            mask_cat = torch.cat([m_lat, torch.zeros_like(m_lat)], dim=-2)
            latents = randn_tensor(cond_cat.shape, generator=generator, device=self.device, dtype=self.weight_dtype)

            self.scheduler.set_timesteps(steps, device=self.device)
            latents = latents * self.scheduler.init_noise_sigma
            do_cfg = cfg > 1.0
            if do_cfg:
                cond_cat = torch.cat([torch.cat([p_lat, torch.zeros_like(g_lat)], dim=-2), cond_cat])
                mask_cat = torch.cat([mask_cat] * 2)

            params = set(inspect.signature(self.scheduler.step).parameters.keys())
            step_kw: dict[str, Any] = {}
            if "eta" in params:
                step_kw["eta"] = 1.0
            if "generator" in params and generator is not None:
                step_kw["generator"] = generator

            for t in self.scheduler.timesteps:
                lat_in = torch.cat([latents] * 2) if do_cfg else latents
                lat_in = self.scheduler.scale_model_input(lat_in, t)
                pred = self.unet(
                    torch.cat([lat_in, mask_cat, cond_cat], dim=1),
                    t.to(self.device),
                    encoder_hidden_states=None,
                    return_dict=False,
                )[0]
                if do_cfg:
                    u, c = pred.chunk(2)
                    pred = u + cfg * (c - u)
                latents = self.scheduler.step(pred, t, latents, **step_kw).prev_sample

            out_lat = latents.split(latents.shape[-2] // 2, dim=-2)[0]
            out_lat = (1.0 / self.vae.config.scaling_factor) * out_lat
            decoded = self.vae.decode(out_lat.to(self.device, dtype=self.vae.dtype)).sample
            if torch.isnan(decoded).any() or torch.isinf(decoded).any() or decoded.abs().max().item() < 1e-4:
                self.vae.to(dtype=torch.float32)
                decoded = self.vae.decode(out_lat.to(self.device, dtype=torch.float32)).sample
                self.vae.to(dtype=self.weight_dtype)

            arr = (decoded / 2.0 + 0.5).clamp(0.0, 1.0).cpu().permute(0, 2, 3, 1).float().numpy()
            arr = (arr * 255.0).round().clip(0, 255).astype(np.uint8)
            return Image.fromarray(arr[0])

    app = FastAPI(title="VestiAI CatVTON Wrapper GPU Worker", version="2.0.0")
    gpu_lock = threading.Lock()
    state: dict[str, Any] = {"pipe": None, "parser": None, "dtype": None}
    jobs: dict[str, dict[str, Any]] = {}

    def clear_cuda() -> None:
        gc.collect()
        gc.collect()
        torch.cuda.empty_cache()

    def resolve_dtype(precision: str) -> torch.dtype:
        p = (precision or "fp16").lower().strip()
        if p == "bf16" and torch.cuda.is_bf16_supported():
            return torch.bfloat16
        if p == "fp32":
            return torch.float32
        return torch.float16

    def load_models(mixed_precision: str = "fp16"):
        if state["parser"] is None:
            state["parser"] = FashnHumanParser(device="cpu")
        dt = resolve_dtype(mixed_precision)
        if state["pipe"] is None or state["dtype"] != dt:
            state["pipe"] = None
            clear_cuda()
            state["pipe"] = CatVTONPipe(dt)
            state["dtype"] = dt
        return state["pipe"], state["parser"]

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

    def build_auto_mask(parser: FashnHumanParser, raw_p: Image.Image, category: str) -> Image.Image:
        seg = parser.predict(np.array(raw_p))
        h, w = seg.shape
        cat = normalize_category(category)
        if cat == "dress":
            target = np.isin(seg, [3, 4, 5, 6, 16])
        elif cat in ("trousers", "skirt"):
            target = np.isin(seg, [5, 6, 7])
        else:
            target = np.isin(seg, [3, 16])
        mask = target.astype(np.uint8) * 255
        if cat == "jacket":
            ys, xs = np.where(mask > 0)
            if len(ys) > 0:
                mask[
                    int(ys.max()) : min(h, int(ys.max()) + int(h * 0.20)),
                    max(0, int(xs.min()) - int(w * 0.04)) : min(w, int(xs.max()) + int(w * 0.04)),
                ] = 255
        mask = cv2.dilate(mask, np.ones((15, 15), np.uint8), iterations=1)
        mask[np.isin(seg, [1, 2, 9, 11, 13, 15, 17])] = 0
        return Image.fromarray(mask).convert("L")

    def verify_token(x_worker_token: str = Header(default="")) -> None:
        if not hmac.compare_digest((x_worker_token or "").strip().encode("utf-8"), worker_token.encode("utf-8")):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid X-Worker-Token")

    def execute_tryon(
        person_bytes: bytes,
        garment_bytes: bytes,
        mask_bytes: Optional[bytes],
        category: str,
        resolution: str,
        mask_grow: int,
        mixed_precision: str,
        steps: int,
        cfg: float,
        seed: int,
    ) -> tuple[bytes, int, str]:
        p_open = Image.open(BytesIO(person_bytes))
        raw_p = (ImageOps.exif_transpose(p_open) or p_open).convert("RGB")
        g_open = Image.open(BytesIO(garment_bytes))
        raw_g = (ImageOps.exif_transpose(g_open) or g_open).convert("RGB")
        raw_m = None
        if mask_bytes:
            m_open = Image.open(BytesIO(mask_bytes))
            raw_m = (ImageOps.exif_transpose(m_open) or m_open).convert("L")

        size = (768, 1024) if resolution == "720p" else (576, 768)
        actual_seed = seed if seed >= 0 else int(time.time()) % (2**31)

        t0 = time.monotonic()
        with gpu_lock:
            pipe, parser = load_models(mixed_precision)
            if raw_m is None:
                raw_m = build_auto_mask(parser, raw_p, category)
            elif raw_m.size != raw_p.size:
                raw_m = raw_m.resize(raw_p.size, Image.Resampling.NEAREST)

            if mask_grow != 0:
                m_t = expand_mask(to_tensor(raw_m), int(mask_grow))
                raw_m = to_pil_image(m_t[0].clamp(0.0, 1.0)).convert("L")

            p_pad, bbox = pad_image(raw_p, size)
            g_pad, _ = pad_image(raw_g, size)
            m_pad, _ = pad_image(raw_m.convert("RGB"), size)
            m_proc = VaeImageProcessor(vae_scale_factor=8, do_normalize=False, do_binarize=True, do_convert_grayscale=True)
            m_blur = m_proc.blur(m_pad.convert("L"), blur_factor=9)

            gen = torch.Generator(device="cuda").manual_seed(actual_seed)
            out_pad = pipe(p_pad, g_pad, m_blur, max(10, min(steps, 80)), float(cfg), gen)
            restored = restore_image(out_pad, raw_p.size, bbox)
            clear_cuda()

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        if np.asarray(restored).max() < 2:
            raise RuntimeError("CatVTON VAE produced an empty image.")

        restored.thumbnail((720, 720) if resolution == "480p" else (1536, 1536), Image.Resampling.LANCZOS)
        buf = BytesIO()
        restored.save(buf, format="JPEG", quality=95, subsampling=0)
        return buf.getvalue(), elapsed_ms, "comfyui-catvton-wrapper"

    @app.get("/health")
    def health(x_worker_token: str = Header(default="")):
        verify_token(x_worker_token)
        return {
            "status": "healthy",
            "service": "vestiai-catvton-worker",
            "engine": "catvton-wrapper-direct",
            "model": "comfyui-catvton-wrapper",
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
        mask_grow: int = Form(25),
        mixed_precision: str = Form("fp16"),
        steps: int = Form(40),
        cfg: float = Form(2.5),
        seed: int = Form(42),
    ):
        try:
            m_bytes = mask_image.file.read() if mask_image is not None else None
            jpeg_bytes, elapsed_ms, model_name = execute_tryon(
                person_image.file.read(),
                garment_image.file.read(),
                m_bytes,
                category,
                resolution,
                mask_grow,
                mixed_precision,
                steps,
                cfg,
                seed,
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc
        return Response(
            content=jpeg_bytes,
            media_type="image/jpeg",
            headers={"X-Model-Name": model_name, "X-Generation-Ms": str(elapsed_ms)},
        )

    @app.post("/tryon/async", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(verify_token)])
    def tryon_async(
        person_image: UploadFile = File(...),
        garment_image: UploadFile = File(...),
        mask_image: Optional[UploadFile] = File(None),
        category: str = Form("jacket"),
        resolution: str = Form("720p"),
        mask_grow: int = Form(25),
        mixed_precision: str = Form("fp16"),
        steps: int = Form(40),
        cfg: float = Form(2.5),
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
                jpeg_bytes, elapsed_ms, model_name = execute_tryon(
                    p_bytes, g_bytes, m_bytes, category, resolution, mask_grow, mixed_precision, steps, cfg, seed
                )
                jobs[job_id] = {
                    "status": "completed",
                    "data": jpeg_bytes,
                    "elapsed_ms": elapsed_ms,
                    "model_name": model_name,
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
            raise HTTPException(status_code=500, detail=job.get("detail") or "CatVTON generation failed")
        return Response(
            content=job["data"],
            media_type="image/jpeg",
            headers={
                "X-Model-Name": str(job.get("model_name") or "comfyui-catvton-wrapper"),
                "X-Generation-Ms": str(job.get("elapsed_ms") or 0),
            },
        )

    load_models("fp16")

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
        raise RuntimeError(f"CatVTON server failed to start on 127.0.0.1:{listen_port}.")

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
    t0 = time.time()
    assert cf_proc.stdout is not None
    while time.time() - t0 < 45:
        line = cf_proc.stdout.readline()
        if not line and cf_proc.poll() is not None:
            break
        m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line or "")
        if m:
            tunnel_url = m.group(0)
            break

    if not tunnel_url:
        cf_proc.terminate()
        server.should_exit = True
        raise RuntimeError("Cloudflare tunnel did not start within 45s. Please re-run this cell.")

    print("=" * 68, flush=True)
    print("VestiAI CatVTON Wrapper GPU Worker is LIVE!", flush=True)
    print(f"Tunnel URL   : {tunnel_url}", flush=True)
    print(f"Worker Token : {worker_token}", flush=True)
    print("Paste these into VestiAI Studio -> Connect External GPU!", flush=True)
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

    worker_file = os.path.join(tempfile.gettempdir(), "vestiai_catvton_wrapper_worker.py")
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
            raise RuntimeError(f"CatVTON worker exited with code {exit_code}.")
    except KeyboardInterrupt:
        print("\nStopping CatVTON GPU worker...")
    finally:
        stop_subprocess()


if __name__ == "__main__":
    if "--worker" in sys.argv:
        _launch_worker()
    else:
        _setup_environment()
        _run_in_clean_subprocess()
