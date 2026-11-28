"""
VestiAI External GPU Inference Worker — CatVTON-Flux (nftblackmagic/catvton-flux)
Runs FLUX.1-Fill + CatVTON virtual try-on on external CUDA GPUs (Google Colab T4/L4/A100,
Kaggle, RunPod, Vast.ai) with automatic human-parsing clothing masks via fashn-human-parser.
Memory-optimized for 15 GB Colab T4 (two-phase 4-bit T5 embed caching + 4-bit denoiser + CPU parser + VAE tiling)
and full bfloat16 precision on >= 22 GB L4 / A100 / RTX 4090 GPUs.
"""
import gc
import hmac
import os
import sys
import threading
import time
from io import BytesIO

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True,garbage_collection_threshold:0.9")
os.environ["PYTORCH_NO_CUDA_MEMORY_CACHING"] = "0"  # keep caching, but we noop the warmup below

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

import cv2
import diffusers.models.model_loading_utils
import diffusers.models.modeling_utils
import diffusers.pipelines.pipeline_utils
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

_noop_warmup = lambda *args, **kwargs: None  # noqa: E731
for _mod in list(sys.modules.values()):
    if _mod is not None and getattr(_mod, "__name__", "").startswith(("diffusers", "transformers")):
        for _attr in ("caching_allocator_warmup", "_caching_allocator_warmup"):
            if hasattr(_mod, _attr):
                setattr(_mod, _attr, _noop_warmup)
transformers.modeling_utils.caching_allocator_warmup = _noop_warmup
transformers.modeling_utils._caching_allocator_warmup = _noop_warmup
diffusers.models.model_loading_utils._caching_allocator_warmup = _noop_warmup
diffusers.models.modeling_utils._caching_allocator_warmup = _noop_warmup
diffusers.pipelines.pipeline_utils._caching_allocator_warmup = _noop_warmup
# Also patch at the torch.cuda level to prevent any future warmup calls
if hasattr(torch.cuda, "caching_allocator_warmup"):
    torch.cuda.caching_allocator_warmup = _noop_warmup

WORKER_TOKEN = os.environ.get("VESTIAI_WORKER_TOKEN", "").strip()
HF_TOKEN = (os.environ.get("HF_TOKEN") or "").strip() or None
BASE_FLUX_REPO = os.environ.get("CATVTON_BASE_REPO", "Freepik/flux.1-lite-8B").strip()
FORCE_QUANTIZED = os.environ.get("CATVTON_FLUX_QUANTIZE", "auto").lower().strip()

DEFAULT_PROMPT_DESCS = (
    "jacket garment",
    "shirt garment",
    "tshirt garment",
    "dress garment",
    "trousers garment",
    "skirt garment",
    "garment",
)

app = FastAPI(title="VestiAI CatVTON-Flux GPU Worker", version="1.3.0")
_gpu_lock = threading.Lock()
_pipe = None
_parser = None
_model_label = "catvton-flux-beta"
_embed_cache: dict[str, tuple[torch.Tensor, torch.Tensor]] = {}


def _clear_cuda() -> None:
    sys.last_traceback = sys.last_value = sys.last_type = None
    gc.collect()
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        if hasattr(torch.cuda, "ipc_collect"):
            torch.cuda.ipc_collect()


def _ensure_free_vram(min_gb: float, phase: str) -> None:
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
            f"Only {free_gb:.1f} GB GPU VRAM is free before {phase}. "
            "Restart your GPU worker session and try again."
        )


def _get_vram_gb() -> float:
    if not torch.cuda.is_available():
        return 0.0
    return round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2)


def _use_4bit(vram_gb: float) -> bool:
    if FORCE_QUANTIZED == "4bit":
        return True
    if FORCE_QUANTIZED == "bf16":
        return False
    return vram_gb < 22.0


def _build_prompt(desc: str) -> str:
    clean = (desc or "garment").strip()[:120] or "garment"
    return (
        f"Pair of images showing clothing on a model; [IMAGE1] Product shot of {clean}. "
        "[IMAGE2] Same garment worn naturally with face, hair, and background unchanged."
    )


def _encode_prompts_on_gpu(prompts: list[str]) -> None:
    _clear_cuda()
    _ensure_free_vram(5.0, "prompt encoding")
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
            BASE_FLUX_REPO,
            subfolder="text_encoder",
            torch_dtype=torch.bfloat16,
            token=HF_TOKEN,
        ).to("cuda")
        t5 = T5EncoderModel.from_pretrained(
            BASE_FLUX_REPO,
            subfolder="text_encoder_2",
            quantization_config=t5_bnb,
            device_map={"": 0},
            torch_dtype=torch.bfloat16,
            token=HF_TOKEN,
        )
        enc_pipe = FluxFillPipeline.from_pretrained(
            BASE_FLUX_REPO,
            vae=None,
            transformer=None,
            text_encoder=clip,
            text_encoder_2=t5,
            torch_dtype=torch.bfloat16,
            token=HF_TOKEN,
        )
        with torch.inference_mode():
            for p in prompts:
                if p not in _embed_cache:
                    pe, ppe, _ = enc_pipe.encode_prompt(
                        prompt=p,
                        prompt_2=None,
                        device=torch.device("cuda"),
                        max_sequence_length=512,
                    )
                    if torch.isnan(pe).any() or torch.isnan(ppe).any():
                        raise RuntimeError("T5/CLIP prompt encoder produced NaN embeddings")
                    _embed_cache[p] = (pe.detach().cpu(), ppe.detach().cpu())
    finally:
        if clip is not None:
            try:
                clip.to("cpu")
            except Exception:
                pass
        del enc_pipe, clip, t5
        _clear_cuda()


def _load_denoiser_pipe(quantized: bool, vram_gb: float):
    global _model_label
    _clear_cuda()
    if quantized:
        _ensure_free_vram(5.0, "4-bit CatVTON-Flux loading")
    dtype = torch.bfloat16
    transformer_repo = (
        "yachty66/4-bit-quantized-catvton-flux"
        if quantized
        else "xiaozaa/catvton-flux-beta"
    )
    _model_label = "catvton-flux-4bit" if quantized else "catvton-flux-beta"

    transformer = FluxTransformer2DModel.from_pretrained(
        transformer_repo,
        torch_dtype=dtype,
        token=HF_TOKEN,
    )

    if quantized:
        pipe = FluxFillPipeline.from_pretrained(
            BASE_FLUX_REPO,
            transformer=transformer,
            text_encoder=None,
            text_encoder_2=None,
            torch_dtype=torch.bfloat16,
            token=HF_TOKEN,
        )
    else:
        pipe = FluxFillPipeline.from_pretrained(
            BASE_FLUX_REPO,
            transformer=transformer,
            torch_dtype=torch.bfloat16,
            token=HF_TOKEN,
        )
        pipe.transformer.to(torch.bfloat16)
        if vram_gb >= 38.0:
            pipe.to("cuda")
        else:
            pipe.enable_model_cpu_offload()

    # Run VAE on CUDA in float32 to prevent T4 GPU bfloat16/fp16 NaN underflow/overflow
    vae_device = "cuda" if vram_gb < 38.0 else pipe.device
    pipe.vae.to(device=vae_device, dtype=torch.float32)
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


def _load_models():
    global _pipe, _parser
    if _parser is None:
        _parser = FashnHumanParser(device="cpu")

    if _pipe is None:
        vram_gb = _get_vram_gb()
        quantized = _use_4bit(vram_gb)
        try:
            if quantized:
                missing = [_build_prompt(d) for d in DEFAULT_PROMPT_DESCS if _build_prompt(d) not in _embed_cache]
                if missing:
                    _encode_prompts_on_gpu(missing)
            _pipe = _load_denoiser_pipe(quantized, vram_gb)
        except Exception:
            _pipe = None
            _clear_cuda()
            raise

    return _pipe, _parser


def verify_token(x_worker_token: str = Header(default="")) -> None:
    if not WORKER_TOKEN:
        return
    if not hmac.compare_digest((x_worker_token or "").strip().encode("utf-8"), WORKER_TOKEN.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Worker-Token header",
        )


def _pad_to_canvas(img: Image.Image, target_size: tuple[int, int], fill=(255, 255, 255)):
    """Resize preserving aspect ratio and pad to target_size; return padded img and crop box."""
    tw, th = target_size
    ow, oh = img.size
    scale = min(tw / ow, th / oh)
    nw, nh = max(1, round(ow * scale)), max(1, round(oh * scale))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (tw, th), fill)
    px = (tw - nw) // 2
    py = (th - nh) // 2
    canvas.paste(resized, (px, py))
    return canvas, (px, py, px + nw, py + nh)


def _normalize_category(category: str) -> str:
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


def _build_clothing_mask(parser: FashnHumanParser, person_canvas: Image.Image, category: str) -> Image.Image:
    """
    Generate an automatic binary clothing mask (255 = replace, 0 = keep) from fashn-human-parser.
    Class IDs: 1=face, 2=hair, 3=top, 4=dress, 5=skirt, 6=pants, 7=belt, 9=hat, 10=scarf,
               11=glasses, 12=arms, 13=hands, 14=legs, 15=feet, 16=torso, 17=jewelry.
    """
    seg = parser.predict(np.array(person_canvas))
    h, w = seg.shape
    cat = _normalize_category(category)

    if cat == "dress":
        target = np.isin(seg, [3, 4, 5, 6, 16])
    elif cat in ("trousers", "skirt"):
        target = np.isin(seg, [5, 6, 7])
    else:
        target = np.isin(seg, [3, 16])

    mask = target.astype(np.uint8) * 255

    # Expand jacket/coat masks below the waistband so blazers & trenches are not cropped at belt
    if cat == "jacket":
        ys, xs = np.where(mask > 0)
        if len(ys) > 0:
            y_bottom = int(ys.max())
            x_min = max(0, int(xs.min()) - int(w * 0.04))
            x_max = min(w, int(xs.max()) + int(w * 0.04))
            y_ext = min(h, y_bottom + int(h * 0.22))
            mask[y_bottom:y_ext, x_min:x_max] = 255

    kernel = np.ones((17, 17), np.uint8)
    mask = cv2.dilate(mask, kernel, iterations=1)

    protected = np.isin(seg, [1, 2, 9, 11, 13, 15, 17])
    mask[protected] = 0
    return Image.fromarray(mask).convert("RGB")


def _get_prompt_embeds_for_t4(prompt: str, category: str) -> tuple[torch.Tensor, torch.Tensor]:
    norm_cat = _normalize_category(category)
    key = (
        prompt
        if prompt in _embed_cache
        else (
            _build_prompt(f"{norm_cat} garment")
            if _build_prompt(f"{norm_cat} garment") in _embed_cache
            else _build_prompt("garment")
        )
    )
    pe, ppe = _embed_cache[key]
    return pe.to("cuda", dtype=torch.bfloat16), ppe.to("cuda", dtype=torch.bfloat16)


@app.get("/health")
def health(x_worker_token: str = Header(default="")):
    verify_token(x_worker_token)
    has_cuda = torch.cuda.is_available()
    gpu_name = torch.cuda.get_device_name(0) if has_cuda else "CPU"
    vram_gb = _get_vram_gb()
    return {
        "status": "healthy",
        "service": "vestiai-gpu-worker",
        "model": "catvton-flux-4bit" if _use_4bit(vram_gb) else "catvton-flux-beta",
        "device": "cuda" if has_cuda else "cpu",
        "gpu_name": gpu_name,
        "vram_gb": vram_gb,
    }


_jobs: dict[str, dict] = {}


def _execute_tryon_bytes(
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
    raw_person = (ImageOps.exif_transpose(_p_opened) or _p_opened).convert("RGB")
    _g_opened = Image.open(BytesIO(garment_bytes))
    raw_garment = (ImageOps.exif_transpose(_g_opened) or _g_opened).convert("RGB")

    vram_gb = _get_vram_gb()
    quantized = _use_4bit(vram_gb)
    size = (768, 1024) if (resolution == "720p" and vram_gb >= 20.0) else (576, 768)
    steps = max(12, min(num_timesteps, 50))

    person_canvas, crop_box = _pad_to_canvas(raw_person, size, fill=(255, 255, 255))
    garment_canvas, _ = _pad_to_canvas(raw_garment, size, fill=(255, 255, 255))

    rgb_tf = transforms.Compose([transforms.ToTensor(), transforms.Normalize([0.5], [0.5])])
    mask_tf = transforms.Compose([transforms.ToTensor()])

    t0 = time.monotonic()
    try:
        with _gpu_lock:
            pipe, parser = _load_models()
            mask_pil = _build_clothing_mask(parser, person_canvas, category)

            image_tensor = rgb_tf(person_canvas)
            garment_tensor = rgb_tf(garment_canvas)
            mask_tensor = mask_tf(mask_pil)[:1]

            inpaint_image = torch.cat([garment_tensor, image_tensor], dim=2)
            extended_mask = torch.cat([torch.zeros_like(mask_tensor), mask_tensor], dim=2)

            prompt = _build_prompt(garment_description.strip() or f"{category} garment")
            gen_device = "cuda" if (torch.cuda.is_available() and vram_gb >= 38.0) else "cpu"
            generator = torch.Generator(device=gen_device).manual_seed(seed)

            if quantized:
                pe, ppe = _get_prompt_embeds_for_t4(prompt, category)
                pipe_kwargs = {"prompt_embeds": pe, "pooled_prompt_embeds": ppe}
            else:
                pipe_kwargs = {"prompt": prompt, "max_sequence_length": 512}

            with torch.inference_mode():
                result = pipe(
                    height=size[1],
                    width=size[0] * 2,
                    image=inpaint_image,
                    mask_image=extended_mask,
                    num_inference_steps=steps,
                    generator=generator,
                    guidance_scale=guidance_scale,
                    **pipe_kwargs,
                ).images[0]

            _clear_cuda()
    except Exception as exc:
        _clear_cuda()
        raise RuntimeError(f"{type(exc).__name__}: {exc}") from exc

    elapsed_ms = int((time.monotonic() - t0) * 1000)

    tryon_canvas = result.crop((size[0], 0, size[0] * 2, size[1]))
    cropped = tryon_canvas.crop(crop_box)
    if np.asarray(cropped).max() < 2:
        raise RuntimeError("GPU VAE produced an all-black image (numerical overflow).")
    final_img = cropped.resize(raw_person.size, Image.Resampling.LANCZOS)

    if resolution == "480p":
        final_img.thumbnail((720, 720), Image.Resampling.LANCZOS)
    else:
        final_img.thumbnail((1536, 1536), Image.Resampling.LANCZOS)

    buf = BytesIO()
    final_img.save(buf, format="JPEG", quality=95, subsampling=0)
    return buf.getvalue(), elapsed_ms, _model_label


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
        jpeg_bytes, elapsed_ms, model_name = _execute_tryon_bytes(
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
        headers={
            "X-Model-Name": model_name,
            "X-Generation-Ms": str(elapsed_ms),
        },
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
    import uuid

    p_bytes = person_image.file.read()
    g_bytes = garment_image.file.read()
    job_id = uuid.uuid4().hex[:24]
    if len(_jobs) > 20:
        for old_id in list(_jobs.keys())[:-10]:
            _jobs.pop(old_id, None)
    _jobs[job_id] = {"status": "processing"}

    def _bg() -> None:
        try:
            jpeg_bytes, elapsed_ms, model_name = _execute_tryon_bytes(
                p_bytes,
                g_bytes,
                category,
                resolution,
                garment_description,
                num_timesteps,
                guidance_scale,
                seed,
            )
            _jobs[job_id] = {
                "status": "completed",
                "data": jpeg_bytes,
                "elapsed_ms": elapsed_ms,
                "model_name": model_name,
            }
        except Exception as exc:
            _jobs[job_id] = {"status": "failed", "detail": str(exc)}

    threading.Thread(target=_bg, daemon=True).start()
    return {"job_id": job_id, "status": "processing"}


@app.get("/tryon/status/{job_id}", dependencies=[Depends(verify_token)])
def tryon_status(job_id: str):
    job = _jobs.get(job_id)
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
            "X-Model-Name": str(job.get("model_name") or _model_label),
            "X-Generation-Ms": str(job.get("elapsed_ms") or 0),
        },
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8001")))
