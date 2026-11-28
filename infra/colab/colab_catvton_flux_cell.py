"""
VestiAI Single-Cell Google Colab Launcher — CatVTON-Flux (nftblackmagic/catvton-flux)

HOW TO USE (Zero HF Token Required — Memory-Safe for Free Colab T4 15GB):
1. Open https://colab.research.google.com -> New notebook (if an earlier run OOMed, click Runtime -> Restart session first!)
2. Runtime -> Change runtime type -> T4 / L4 / A100 GPU
3. Paste THIS ENTIRE FILE into a single code cell (do NOT copy raw .ipynb JSON!)
4. Click Run. On < 22GB GPUs (T4), pre-computes 4-bit T5 prompt embeddings first and frees T5 before loading 4-bit CatVTON-Flux.
"""
import gc
import hmac
import importlib
import linecache
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import threading
import time
from io import BytesIO
from typing import Any

# Must be set before importing torch to reduce CUDA allocation fragmentation on 15GB T4
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True,garbage_collection_threshold:0.9")
# Prevent multi-GB warmup allocations that OOM 15GB T4s
os.environ["PYTORCH_NO_CUDA_MEMORY_CACHING"] = "0"  # keep caching, but we noop the warmup below
if os.path.isdir("/kaggle/working"):
    os.environ.setdefault("HF_HOME", "/tmp/hf_cache")

BASE_FLUX_REPO = "Freepik/flux.1-lite-8B"
DEFAULT_PROMPT_DESCS = (
    "jacket garment",
    "shirt garment",
    "tshirt garment",
    "dress garment",
    "trousers garment",
    "skirt garment",
    "garment",
)


def _setup_colab():
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError(
            "\n" + "=" * 72 + "\n"
            "CUDA GPU IS NOT ACTIVE!\n"
            "• In Kaggle: Look at the right panel -> 'Notebook options' -> 'Accelerator'\n"
            "  Change from 'None' to 'GPU T4 x2' (and make sure 'Internet' is set to 'On').\n"
            "• In Google Colab: Top menu -> 'Runtime' -> 'Change runtime type' -> Select 'T4 GPU' -> Save.\n"
            "Then run this notebook cell again."
            "\n" + "=" * 72
        )
    vram = torch.cuda.get_device_properties(0).total_memory / 1e9
    print(f"GPU Ready: {torch.cuda.get_device_name(0)} ({vram:.1f} GB VRAM)")

    check_cmd = [
        sys.executable,
        "-c",
        (
            "import torch, diffusers, transformers, accelerate, peft, bitsandbytes, "
            "fashn_human_parser, fastapi, uvicorn, multipart, cv2, sentencepiece; "
            "from diffusers import FluxFillPipeline, FluxTransformer2DModel; "
            "from peft import PeftConfig; "
            "from transformers import CLIPTextConfig, CLIPTextModel, T5Config, T5EncoderModel; "
            "CLIPTextModel(CLIPTextConfig(vocab_size=64, hidden_size=32, intermediate_size=64, "
            "num_hidden_layers=1, num_attention_heads=2, max_position_embeddings=16))"
            "(input_ids=torch.tensor([[1, 2]])); "
            "T5EncoderModel(T5Config(vocab_size=64, d_model=32, d_kv=16, d_ff=64, num_layers=1, num_heads=2))"
            "(input_ids=torch.tensor([[1, 2]]))"
        ),
    ]
    if subprocess.run(check_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
        print("Installing CatVTON-Flux worker packages (takes ~1-2 min)...")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "-q",
                "-U",
                "diffusers>=0.32.2",
                "transformers>=4.48.0",
                "accelerate>=1.0.0",
                "peft>=0.14.0",
                "bitsandbytes>=0.45.0",
                "sentencepiece",
                "protobuf",
                "fashn-human-parser",
                "fastapi",
                "uvicorn",
                "python-multipart",
            ],
            check=True,
        )
        if subprocess.run(check_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
            print("Repairing partially cached Hugging Face packages on disk...")
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "install",
                    "-q",
                    "--force-reinstall",
                    "--no-deps",
                    "diffusers>=0.32.2",
                    "transformers>=4.48.0",
                    "accelerate>=1.0.0",
                    "peft>=0.14.0",
                ],
                check=True,
            )
            subprocess.run(check_cmd, check=True)
    # Purge any stale modules pre-loaded in this notebook kernel
    for _mod_name in list(sys.modules):
        if _mod_name.startswith(("diffusers", "transformers", "peft", "accelerate", "huggingface_hub")):
            sys.modules.pop(_mod_name, None)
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
    importlib.invalidate_caches()


def _patch_transformers_compatibility():
    """Ensure transformers.modeling_utils has slice_logits_to_keep before diffusers/peft import."""
    try:
        import transformers.modeling_utils

        if not hasattr(transformers.modeling_utils, "slice_logits_to_keep"):
            def _slice_logits_to_keep(hidden_states, logits_to_keep=0):
                if logits_to_keep is None or logits_to_keep == 0:
                    return hidden_states
                if isinstance(logits_to_keep, int):
                    return hidden_states[:, -logits_to_keep:]
                return hidden_states[:, logits_to_keep]

            transformers.modeling_utils.slice_logits_to_keep = _slice_logits_to_keep
            try:
                import transformers
                transformers.slice_logits_to_keep = _slice_logits_to_keep
            except Exception:
                pass
    except Exception:
        pass


def _disable_caching_warmup():
    """Prevent transformers/diffusers from pre-allocating multi-GB warmup chunks on 15GB GPUs."""
    _patch_transformers_compatibility()
    import diffusers.models.model_loading_utils
    import diffusers.models.modeling_utils
    import diffusers.pipelines.pipeline_utils
    import transformers.modeling_utils

    noop = lambda *args, **kwargs: None  # noqa: E731
    for mod in list(sys.modules.values()):
        name = getattr(mod, "__name__", "")
        if mod is None or not name.startswith(("diffusers", "transformers")):
            continue
        for attr in ("caching_allocator_warmup", "_caching_allocator_warmup"):
            if hasattr(mod, attr):
                setattr(mod, attr, noop)
    transformers.modeling_utils.caching_allocator_warmup = noop
    transformers.modeling_utils._caching_allocator_warmup = noop
    diffusers.models.model_loading_utils._caching_allocator_warmup = noop
    diffusers.models.modeling_utils._caching_allocator_warmup = noop
    diffusers.pipelines.pipeline_utils._caching_allocator_warmup = noop


def _build_prompt(desc: str) -> str:
    clean = (desc or "garment").strip()[:120] or "garment"
    return (
        f"Pair of images showing clothing on a model; [IMAGE1] Product shot of {clean}. "
        "[IMAGE2] Same garment worn naturally with face, hair, and background unchanged."
    )


def _launch_worker():
    _patch_transformers_compatibility()
    _disable_caching_warmup()

    import cv2
    import numpy as np
    import torch
    import uvicorn
    from diffusers import FluxFillPipeline, FluxTransformer2DModel
    from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Response, UploadFile, status
    from fashn_human_parser import FashnHumanParser
    from PIL import Image, ImageOps
    from torchvision import transforms
    from transformers import BitsAndBytesConfig as TransformersBitsAndBytesConfig
    from transformers import CLIPTextModel, T5EncoderModel

    # Also monkey-patch at the accelerate/torch level to prevent any future warmup calls
    try:
        import torch.cuda
        if hasattr(torch.cuda, "caching_allocator_warmup"):
            torch.cuda.caching_allocator_warmup = lambda *a, **kw: None  # noqa: E731
    except Exception:
        pass

    import builtins

    prev_stop = getattr(builtins, "_vestiai_stop_worker", None)
    if callable(prev_stop):
        prev_stop()

    worker_token = secrets.token_urlsafe(24)
    app = FastAPI(title="VestiAI CatVTON-Flux GPU Worker", version="1.3.0")
    gpu_lock = threading.Lock()
    state: dict[str, Any] = {"pipe": None, "parser": None, "model_label": "catvton-flux-beta", "embed_cache": {}}

    def clear_cuda():
        sys.last_traceback = sys.last_value = sys.last_type = None
        gc.collect()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            if hasattr(torch.cuda, "ipc_collect"):
                torch.cuda.ipc_collect()

    def get_vram_gb() -> float:
        return round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2) if torch.cuda.is_available() else 0.0

    def ensure_free_vram(min_gb: float, phase: str):
        if not torch.cuda.is_available():
            return
        # Aggressively free cached memory before checking
        torch.cuda.empty_cache()
        gc.collect()
        free_bytes = torch.cuda.mem_get_info()[0]
        reusable_bytes = max(0, torch.cuda.memory_reserved() - torch.cuda.memory_allocated())
        free_gb = (free_bytes + reusable_bytes) / 1e9
        if free_gb < min_gb:
            raise RuntimeError(
                f"Only {free_gb:.1f} GB GPU VRAM is free before {phase} (an earlier un-restarted cell in this Colab kernel is still holding VRAM). "
                "Click Runtime -> Restart session in Colab and run this cell once cleanly."
            )

    def encode_prompts_on_gpu(prompts: list[str]):
        """Load 4-bit T5 + CLIP onto empty GPU, compute CPU prompt embeddings, then completely free encoders."""
        clear_cuda()
        ensure_free_vram(5.0, "prompt encoding")
        print(f"Pre-encoding {len(prompts)} prompt(s) in 4-bit bfloat16 (T5 freed afterwards to save VRAM)...")
        t5_bnb = TransformersBitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
        )
        clip = None
        t5 = None
        enc_pipe = None
        try:
            clip = CLIPTextModel.from_pretrained(
                BASE_FLUX_REPO, subfolder="text_encoder", torch_dtype=torch.bfloat16
            ).to("cuda")
            t5 = T5EncoderModel.from_pretrained(
                BASE_FLUX_REPO,
                subfolder="text_encoder_2",
                quantization_config=t5_bnb,
                device_map={"": 0},
                torch_dtype=torch.bfloat16,
            )
            enc_pipe = FluxFillPipeline.from_pretrained(
                BASE_FLUX_REPO,
                vae=None,
                transformer=None,
                text_encoder=clip,
                text_encoder_2=t5,
                torch_dtype=torch.bfloat16,
            )
            with torch.inference_mode():
                for p in prompts:
                    if p not in state["embed_cache"]:
                        pe, ppe, _ = enc_pipe.encode_prompt(
                            prompt=p,
                            prompt_2=None,
                            device=torch.device("cuda"),
                            max_sequence_length=512,
                        )
                        if torch.isnan(pe).any() or torch.isnan(ppe).any():
                            raise RuntimeError("T5/CLIP prompt encoder produced NaN embeddings")
                        state["embed_cache"][p] = (pe.detach().cpu(), ppe.detach().cpu())
        finally:
            if clip is not None:
                try:
                    clip.to("cpu")
                except Exception:
                    pass
            del enc_pipe, clip, t5
            clear_cuda()

    def load_denoiser_pipe(quantized: bool, vram_gb: float):
        clear_cuda()
        if quantized:
            ensure_free_vram(5.0, "4-bit CatVTON-Flux loading")
        dtype = torch.bfloat16
        repo = "yachty66/4-bit-quantized-catvton-flux" if quantized else "xiaozaa/catvton-flux-beta"
        state["model_label"] = "catvton-flux-4bit" if quantized else "catvton-flux-beta"

        print(f"Loading {state['model_label']} denoiser on {vram_gb:.1f} GB GPU...")
        transformer = FluxTransformer2DModel.from_pretrained(repo, torch_dtype=dtype)
        if quantized:
            # Keep text encoders unloaded (~0 GiB) and run denoiser with pre-encoded prompt embeddings
            pipe = FluxFillPipeline.from_pretrained(
                BASE_FLUX_REPO,
                transformer=transformer,
                text_encoder=None,
                text_encoder_2=None,
                torch_dtype=torch.bfloat16,
            )
            pipe.vae.to(device="cuda", dtype=torch.float32)
        else:
            pipe = FluxFillPipeline.from_pretrained(
                BASE_FLUX_REPO,
                transformer=transformer,
                torch_dtype=torch.bfloat16,
            )
            pipe.transformer.to(torch.bfloat16)
            pipe.vae.to(dtype=torch.float32)
            if vram_gb >= 38.0:
                pipe.to("cuda")
            else:
                pipe.enable_model_cpu_offload()

        # Run VAE in float32 with dtype-safe encode/decode wrappers to prevent T4 GPU NaN overflow
        pipe.vae.enable_slicing()
        pipe.vae.enable_tiling()

        _orig_vae_encode = pipe.vae.encode

        def _safe_vae_encode(x, *args, **kwargs):
            return _orig_vae_encode(x.to(dtype=pipe.vae.dtype), *args, **kwargs)

        pipe.vae.encode = _safe_vae_encode

        _orig_vae_decode = pipe.vae.decode

        def _safe_vae_decode(latents, *args, **kwargs):
            if torch.isnan(latents).any() or torch.isinf(latents).any():
                print("[CatVTON-Flux] Warning: latents contained NaN/Inf, sanitizing before VAE decode...")
                latents = torch.nan_to_num(latents, nan=0.0, posinf=1.0, neginf=-1.0)
            return _orig_vae_decode(latents.to(dtype=pipe.vae.dtype), *args, **kwargs)

        pipe.vae.decode = _safe_vae_decode

        return pipe

    def normalize_category(category: str) -> str:
        c = (category or "jacket").lower().strip()
        if c in ("dress", "dresses", "one-pieces", "onepiece", "gown"):
            return "dress"
        if c in ("trousers", "pants", "jeans", "bottoms", "lower_body", "shorts"):
            return "trousers"
        if c in ("skirt", "skirts"):
            return "skirt"
        if c in ("tshirt", "t-shirt", "tee"):
            return "tshirt"
        if c in ("shirt", "blouse", "top", "tops", "upper_body"):
            return "shirt"
        return "jacket"

    def load_models():
        if state["parser"] is None:
            # Run SegFormer parsing on CPU (~0.25 GB RAM, 0.00 GB GPU VRAM)
            state["parser"] = FashnHumanParser(device="cpu")

        if state["pipe"] is None:
            vram_gb = get_vram_gb()
            quantized = vram_gb < 22.0
            try:
                if quantized:
                    missing = [_build_prompt(d) for d in DEFAULT_PROMPT_DESCS if _build_prompt(d) not in state["embed_cache"]]
                    if missing:
                        encode_prompts_on_gpu(missing)
                state["pipe"] = load_denoiser_pipe(quantized, vram_gb)
            except Exception:
                state["pipe"] = None
                clear_cuda()
                raise
        return state["pipe"], state["parser"]

    def get_prompt_embeds_for_t4(prompt: str, category: str):
        norm_cat = normalize_category(category)
        key = (
            prompt
            if prompt in state["embed_cache"]
            else (
                _build_prompt(f"{norm_cat} garment")
                if _build_prompt(f"{norm_cat} garment") in state["embed_cache"]
                else _build_prompt("garment")
            )
        )
        pe, ppe = state["embed_cache"][key]
        return pe.to("cuda", dtype=torch.bfloat16), ppe.to("cuda", dtype=torch.bfloat16)

    def verify_token(x_worker_token: str = Header(default="")) -> None:
        if not hmac.compare_digest((x_worker_token or "").strip().encode("utf-8"), worker_token.encode("utf-8")):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid X-Worker-Token")

    def pad_to_canvas(img: Image.Image, target_size: tuple[int, int]):
        tw, th = target_size
        ow, oh = img.size
        scale = min(tw / ow, th / oh)
        nw, nh = max(1, round(ow * scale)), max(1, round(oh * scale))
        canvas = Image.new("RGB", (tw, th), (255, 255, 255))
        px, py = (tw - nw) // 2, (th - nh) // 2
        canvas.paste(img.resize((nw, nh), Image.Resampling.LANCZOS), (px, py))
        return canvas, (px, py, px + nw, py + nh)

    def build_clothing_mask(parser: FashnHumanParser, person_canvas: Image.Image, category: str) -> Image.Image:
        seg = parser.predict(np.array(person_canvas))
        h, w = seg.shape
        cat = normalize_category(category)
        target = (
            np.isin(seg, [3, 4, 5, 6, 16])
            if cat == "dress"
            else (np.isin(seg, [5, 6, 7]) if cat in ("trousers", "skirt") else np.isin(seg, [3, 16]))
        )
        mask = target.astype(np.uint8) * 255
        if cat == "jacket":
            ys, xs = np.where(mask > 0)
            if len(ys) > 0:
                mask[
                    int(ys.max()) : min(h, int(ys.max()) + int(h * 0.22)),
                    max(0, int(xs.min()) - int(w * 0.04)) : min(w, int(xs.max()) + int(w * 0.04)),
                ] = 255
        mask = cv2.dilate(mask, np.ones((17, 17), np.uint8), iterations=1)
        mask[np.isin(seg, [1, 2, 9, 11, 13, 15, 17])] = 0
        return Image.fromarray(mask).convert("RGB")

    @app.get("/health")
    def health(x_worker_token: str = Header(default="")):
        verify_token(x_worker_token)
        vram = get_vram_gb()
        return {
            "status": "healthy",
            "service": "vestiai-gpu-worker",
            "model": state["model_label"],
            "device": "cuda" if torch.cuda.is_available() else "cpu",
            "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
            "vram_gb": vram,
        }

    jobs: dict[str, dict[str, Any]] = {}

    def execute_tryon(
        person_bytes: bytes,
        garment_bytes: bytes,
        category: str,
        resolution: str,
        garment_description: str,
        num_timesteps: int,
        guidance_scale: float,
        seed: int,
    ) -> tuple[bytes, int, str]:
        _p_opened = Image.open(BytesIO(person_bytes))
        raw_p = (ImageOps.exif_transpose(_p_opened) or _p_opened).convert("RGB")
        _g_opened = Image.open(BytesIO(garment_bytes))
        raw_g = (ImageOps.exif_transpose(_g_opened) or _g_opened).convert("RGB")
        vram = get_vram_gb()
        quantized = vram < 22.0
        size = (768, 1024) if (resolution == "720p" and vram >= 20.0) else (576, 768)
        p_canv, box = pad_to_canvas(raw_p, size)
        g_canv, _ = pad_to_canvas(raw_g, size)
        rgb_tf = transforms.Compose([transforms.ToTensor(), transforms.Normalize([0.5], [0.5])])
        m_tf = transforms.Compose([transforms.ToTensor()])

        t0 = time.monotonic()
        try:
            with gpu_lock:
                pipe, parser = load_models()
                m_pil = build_clothing_mask(parser, p_canv, category)
                m_ten = m_tf(m_pil)[:1]
                inp = torch.cat([rgb_tf(g_canv), rgb_tf(p_canv)], dim=2)
                ext_m = torch.cat([torch.zeros_like(m_ten), m_ten], dim=2)
                prompt = _build_prompt(garment_description.strip() or f"{category} garment")
                gen = torch.Generator(device="cuda" if vram >= 38.0 else "cpu").manual_seed(seed)

                if quantized:
                    pe, ppe = get_prompt_embeds_for_t4(prompt, category)
                    pipe_kwargs = {"prompt_embeds": pe, "pooled_prompt_embeds": ppe}
                else:
                    pipe_kwargs = {"prompt": prompt, "max_sequence_length": 512}

                with torch.inference_mode():
                    out_img = pipe(
                        height=size[1],
                        width=size[0] * 2,
                        image=inp,
                        mask_image=ext_m,
                        num_inference_steps=max(12, min(num_timesteps, 50)),
                        generator=gen,
                        guidance_scale=guidance_scale,
                        **pipe_kwargs,
                    ).images[0]
                clear_cuda()
        except Exception as exc:
            clear_cuda()
            raise RuntimeError(f"{type(exc).__name__}: {exc}") from exc

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        tryon_crop = out_img.crop((size[0], 0, size[0] * 2, size[1])).crop(box)
        if np.asarray(tryon_crop).max() < 2:
            raise RuntimeError("GPU VAE produced an all-black image (numerical overflow).")
        final_img = tryon_crop.resize(raw_p.size, Image.Resampling.LANCZOS)
        final_img.thumbnail((720, 720) if resolution == "480p" else (1536, 1536), Image.Resampling.LANCZOS)
        buf = BytesIO()
        final_img.save(buf, format="JPEG", quality=95, subsampling=0)
        return buf.getvalue(), elapsed_ms, str(state["model_label"])

    @app.post("/tryon", dependencies=[Depends(verify_token)])
    def run_tryon(
        person_image: UploadFile = File(...),
        garment_image: UploadFile = File(...),
        category: str = Form("jacket"),
        resolution: str = Form("720p"),
        garment_description: str = Form(""),
        num_timesteps: int = Form(18),
        guidance_scale: float = Form(30.0),
        seed: int = Form(42),
    ):
        try:
            jpeg_bytes, elapsed_ms, model_name = execute_tryon(
                person_image.file.read(),
                garment_image.file.read(),
                category,
                resolution,
                garment_description,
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
            headers={"X-Model-Name": model_name, "X-Generation-Ms": str(elapsed_ms)},
        )

    @app.post("/tryon/async", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(verify_token)])
    def start_tryon_async(
        person_image: UploadFile = File(...),
        garment_image: UploadFile = File(...),
        category: str = Form("jacket"),
        resolution: str = Form("720p"),
        garment_description: str = Form(""),
        num_timesteps: int = Form(18),
        guidance_scale: float = Form(30.0),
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
                jpeg_bytes, elapsed_ms, model_name = execute_tryon(
                    p_bytes,
                    g_bytes,
                    category,
                    resolution,
                    garment_description,
                    num_timesteps,
                    guidance_scale,
                    seed,
                )
                jobs[job_id] = {
                    "status": "completed",
                    "data": jpeg_bytes,
                    "elapsed_ms": elapsed_ms,
                    "model_name": model_name,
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
                "X-Model-Name": str(job.get("model_name") or state["model_label"]),
                "X-Generation-Ms": str(job.get("elapsed_ms") or 0),
            },
        )

    import socket
    import urllib.request

    load_models()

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
        raise RuntimeError(f"Local CatVTON-Flux server did not start on 127.0.0.1:{listen_port}.")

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
        try:
            proc.terminate()
        except Exception:
            pass
        server.should_exit = True
        server_thread.join(timeout=3.0)
        state["pipe"] = None
        state["parser"] = None
        state["embed_cache"].clear()
        clear_cuda()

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
    print("VestiAI CatVTON-Flux GPU Worker is LIVE!")
    print(f"Tunnel URL   : {tunnel_url}")
    print(f"Worker Token : {worker_token}")
    print("Paste these into VestiAI Studio -> Connect Colab GPU!")
    print("=" * 64)
    try:
        while proc.poll() is None:
            time.sleep(5)
    finally:
        stop_current_worker()


def _resolve_self_source() -> str | None:
    """Recover the running cell/script source so the GPU worker executes in a clean Python subprocess."""
    for candidate in (globals().get("__file__"), _launch_worker.__code__.co_filename):
        if candidate and os.path.isfile(candidate):
            try:
                with open(candidate, "r", encoding="utf-8") as fh:
                    return fh.read()
            except OSError:
                pass
    lines = linecache.getlines(_launch_worker.__code__.co_filename)
    if lines:
        return "".join(lines)
    return None


def _run_in_clean_subprocess():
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

    worker_script = os.path.join(tempfile.gettempdir(), "vestiai_catvton_flux_worker.py")
    with open(worker_script, "w", encoding="utf-8") as fh:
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

    proc = subprocess.Popen([sys.executable, "-u", worker_script, "--worker"], **popen_kwargs)

    killpg = getattr(os, "killpg", None)
    getpgid = getattr(os, "getpgid", None)

    def stop_subprocess():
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
            raise RuntimeError(f"CatVTON-Flux worker subprocess exited with code {exit_code}.")
    except KeyboardInterrupt:
        print("\nStopping CatVTON-Flux GPU worker...")
    finally:
        stop_subprocess()


if __name__ == "__main__":
    if "--worker" in sys.argv:
        _launch_worker()
    else:
        _setup_colab()
        _run_in_clean_subprocess()
