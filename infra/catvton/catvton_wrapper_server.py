"""
VestiAI External GPU Inference Worker — ComfyUI_CatVTON_Wrapper Engine
Reproduces chflame163/ComfyUI_CatVTON_Wrapper (SD 1.5 Inpainting UNet + SkipAttnProcessor +
sd-vae-ft-mse + zhengchong/CatVTON mix-48k-1024) on Kaggle / Google Colab / Cloud CUDA GPUs
with optional custom mask input or automatic CPU clothing segmentation via fashn-human-parser.
"""
import gc
import hmac
import inspect
import os
import secrets
import sys
import threading
import time
from io import BytesIO
from typing import Any, Optional

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True,garbage_collection_threshold:0.9")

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
from PIL import Image, ImageFilter, ImageOps
from torch.nn import functional as F
from torchvision.transforms.functional import to_pil_image, to_tensor

WORKER_TOKEN = os.environ.get("VESTIAI_WORKER_TOKEN", "").strip()
BASE_INPAINT_REPO = os.environ.get(
    "CATVTON_BASE_REPO", "stable-diffusion-v1-5/stable-diffusion-inpainting"
).strip()
VAE_REPO = os.environ.get("CATVTON_VAE_REPO", "stabilityai/sd-vae-ft-mse").strip()
ATTN_REPO = os.environ.get("CATVTON_ATTN_REPO", "zhengchong/CatVTON").strip()
ATTN_VERSION = os.environ.get("CATVTON_ATTN_VERSION", "mix").strip()

app = FastAPI(title="VestiAI CatVTON Wrapper GPU Worker", version="2.0.0")
_gpu_lock = threading.Lock()
_pipe: Any = None
_parser: Any = None
_pipe_dtype: Optional[torch.dtype] = None


class SkipAttnProcessor(torch.nn.Module):
    """Cross-attention skip processor matching CatVTON UNet adaptation."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__()

    def __call__(
        self,
        attn,
        hidden_states,
        encoder_hidden_states=None,
        attention_mask=None,
        temb=None,
    ):
        return hidden_states


class AttnProcessor2_0(torch.nn.Module):
    """Scaled dot-product self-attention processor for CatVTON."""

    def __init__(self, hidden_size=None, cross_attention_dim=None, **kwargs):
        super().__init__()
        if not hasattr(F, "scaled_dot_product_attention"):
            raise ImportError("AttnProcessor2_0 requires PyTorch 2.0+")

    def __call__(
        self,
        attn,
        hidden_states,
        encoder_hidden_states=None,
        attention_mask=None,
        temb=None,
        *args,
        **kwargs,
    ):
        residual = hidden_states
        if attn.spatial_norm is not None:
            hidden_states = attn.spatial_norm(hidden_states, temb)

        input_ndim = hidden_states.ndim
        channel, height, width = 0, 0, 0
        if input_ndim == 4:
            batch_size, channel, height, width = hidden_states.shape
            hidden_states = hidden_states.view(batch_size, channel, height * width).transpose(1, 2)

        batch_size, sequence_length, _ = (
            hidden_states.shape if encoder_hidden_states is None else encoder_hidden_states.shape
        )

        if attention_mask is not None:
            attention_mask = attn.prepare_attention_mask(attention_mask, sequence_length, batch_size)
            attention_mask = attention_mask.view(batch_size, attn.heads, -1, attention_mask.shape[-1])

        if attn.group_norm is not None:
            hidden_states = attn.group_norm(hidden_states.transpose(1, 2)).transpose(1, 2)

        query = attn.to_q(hidden_states)
        if encoder_hidden_states is None:
            encoder_hidden_states = hidden_states
        elif attn.norm_cross:
            encoder_hidden_states = attn.norm_encoder_hidden_states(encoder_hidden_states)

        key = attn.to_k(encoder_hidden_states)
        value = attn.to_v(encoder_hidden_states)

        inner_dim = key.shape[-1]
        head_dim = inner_dim // attn.heads
        query = query.view(batch_size, -1, attn.heads, head_dim).transpose(1, 2)
        key = key.view(batch_size, -1, attn.heads, head_dim).transpose(1, 2)
        value = value.view(batch_size, -1, attn.heads, head_dim).transpose(1, 2)

        hidden_states = F.scaled_dot_product_attention(
            query, key, value, attn_mask=attention_mask, dropout_p=0.0, is_causal=False
        )
        hidden_states = hidden_states.transpose(1, 2).reshape(batch_size, -1, attn.heads * head_dim)
        hidden_states = hidden_states.to(query.dtype)
        hidden_states = attn.to_out[0](hidden_states)
        hidden_states = attn.to_out[1](hidden_states)

        if input_ndim == 4:
            hidden_states = hidden_states.transpose(-1, -2).reshape(batch_size, channel, height, width)
        if attn.residual_connection:
            hidden_states = hidden_states + residual
        return hidden_states / attn.rescale_output_factor


def _init_adapter(unet, cross_attn_cls=SkipAttnProcessor):
    attn_procs = {}
    for name in unet.attn_processors.keys():
        cross_dim = None if name.endswith("attn1.processor") else unet.config.cross_attention_dim
        if name.startswith("mid_block"):
            hidden_size = unet.config.block_out_channels[-1]
        elif name.startswith("up_blocks"):
            block_id = int(name[len("up_blocks.")])
            hidden_size = list(reversed(unet.config.block_out_channels))[block_id]
        else:
            block_id = int(name[len("down_blocks.")])
            hidden_size = unet.config.block_out_channels[block_id]

        if cross_dim is None:
            attn_procs[name] = AttnProcessor2_0(hidden_size=hidden_size, cross_attention_dim=cross_dim)
        else:
            attn_procs[name] = cross_attn_cls(hidden_size=hidden_size, cross_attention_dim=cross_dim)
    unet.set_attn_processor(attn_procs)
    return torch.nn.ModuleList(unet.attn_processors.values())


def _get_attention_modules(unet):
    attn_blocks = torch.nn.ModuleList()
    for name, param in unet.named_modules():
        if "attn1" in name:
            attn_blocks.append(param)
    return attn_blocks


def _prepare_image_tensor(image: Image.Image) -> torch.Tensor:
    arr = np.array(image.convert("RGB"))[None, :]
    arr = arr.transpose(0, 3, 1, 2)
    return torch.from_numpy(arr).to(dtype=torch.float32) / 127.5 - 1.0


def _prepare_mask_tensor(mask_image: Image.Image) -> torch.Tensor:
    arr = np.array(mask_image.convert("L"))[None, None, :].astype(np.float32) / 255.0
    arr[arr < 0.5] = 0.0
    arr[arr >= 0.5] = 1.0
    return torch.from_numpy(arr)


def resize_and_padding_image(image: Image.Image, size: tuple[int, int]) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """ComfyUI_CatVTON_Wrapper aspect-preserving padding without distortion/cropping."""
    w, h = image.size
    tw, th = size
    if w / h < tw / th:
        new_h = th
        new_w = max(1, w * th // h)
    else:
        new_w = tw
        new_h = max(1, h * tw // w)
    resized = image.resize((new_w, new_h), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", size, color="#FFFFFF")
    px = (tw - new_w) // 2
    py = (th - new_h) // 2
    canvas.paste(resized, (px, py))
    return canvas, (px, py, px + new_w, py + new_h)


def restore_padding_image(image: Image.Image, orig_size: tuple[int, int], bbox: tuple[int, int, int, int]) -> Image.Image:
    cropped = image.crop(bbox)
    return cropped.resize(orig_size, Image.Resampling.LANCZOS)


def expand_mask_tensor(mask: torch.Tensor, grow: int, blur: int = 0) -> torch.Tensor:
    """Reproduces ComfyUI_CatVTON_Wrapper grey dilation/erosion expansion."""
    if grow == 0 and blur <= 0:
        return mask
    kernel = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=np.uint8)
    growmask = mask.reshape((-1, mask.shape[-2], mask.shape[-1]))
    out: list[torch.Tensor] = []
    for m in growmask:
        output = m.numpy().copy()
        for _ in range(abs(grow)):
            if grow < 0:
                output = scipy.ndimage.grey_erosion(output, footprint=kernel)
            else:
                output = scipy.ndimage.grey_dilation(output, footprint=kernel)
        if blur > 0:
            pil_img = Image.fromarray(np.clip(255.0 * output, 0, 255).astype(np.uint8)).filter(
                ImageFilter.GaussianBlur(blur)
            )
            output = np.array(pil_img).astype(np.float32) / 255.0
        out.append(torch.from_numpy(output).unsqueeze(0))
    return torch.cat(out, dim=0)


class CatVTONWrapperPipeline:
    """Exact ComfyUI_CatVTON_Wrapper CatVTONPipeline implementation with FP32 VAE NaN guard."""

    def __init__(
        self,
        base_ckpt: str,
        vae_ckpt: str,
        attn_ckpt: str,
        attn_version: str = "mix",
        weight_dtype: torch.dtype = torch.float16,
        device: str = "cuda",
    ):
        self.device = device
        self.weight_dtype = weight_dtype
        self.noise_scheduler = DDIMScheduler.from_pretrained(base_ckpt, subfolder="scheduler")
        self.vae = AutoencoderKL.from_pretrained(vae_ckpt).to(device, dtype=weight_dtype)
        self.unet = UNet2DConditionModel.from_pretrained(base_ckpt, subfolder="unet").to(device, dtype=weight_dtype)
        _init_adapter(self.unet, cross_attn_cls=SkipAttnProcessor)
        self.attn_modules = _get_attention_modules(self.unet)

        sub_folder = {
            "mix": "mix-48k-1024",
            "vitonhd": "vitonhd-16k-512",
            "dresscode": "dresscode-16k-512",
        }.get(attn_version, "mix-48k-1024")
        attn_root = attn_ckpt if os.path.exists(attn_ckpt) else snapshot_download(repo_id=attn_ckpt)
        load_checkpoint_in_model(self.attn_modules, os.path.join(attn_root, sub_folder, "attention"))

        if device == "cuda":
            torch.set_float32_matmul_precision("high")
            torch.backends.cuda.matmul.allow_tf32 = True

    def _encode_vae(self, pixel_tensor: torch.Tensor) -> torch.Tensor:
        px = pixel_tensor.to(memory_format=torch.contiguous_format, device=self.device, dtype=self.vae.dtype)
        with torch.no_grad():
            latents = self.vae.encode(px).latent_dist.sample()
        return latents * self.vae.config.scaling_factor

    def _decode_vae_safe(self, latents: torch.Tensor) -> Image.Image:
        lat = latents.split(latents.shape[-2] // 2, dim=-2)[0]
        lat = (1.0 / self.vae.config.scaling_factor) * lat
        with torch.no_grad():
            decoded = self.vae.decode(lat.to(self.device, dtype=self.vae.dtype)).sample
            if torch.isnan(decoded).any() or torch.isinf(decoded).any() or decoded.abs().max().item() < 1e-4:
                self.vae.to(dtype=torch.float32)
                decoded = self.vae.decode(lat.to(self.device, dtype=torch.float32)).sample
                self.vae.to(dtype=self.weight_dtype)
        img_tensor = (decoded / 2.0 + 0.5).clamp(0.0, 1.0)
        arr = img_tensor.cpu().permute(0, 2, 3, 1).float().numpy()
        arr = (arr * 255.0).round().clip(0, 255).astype(np.uint8)
        return Image.fromarray(arr[0])

    @torch.no_grad()
    def __call__(
        self,
        image: Image.Image,
        condition_image: Image.Image,
        mask: Image.Image,
        num_inference_steps: int = 40,
        guidance_scale: float = 2.5,
        generator: Optional[torch.Generator] = None,
        eta: float = 1.0,
    ) -> Image.Image:
        concat_dim = -2  # height concatenation per CatVTON paper & ComfyUI_CatVTON_Wrapper
        img_t = _prepare_image_tensor(image).to(self.device, dtype=self.weight_dtype)
        cond_t = _prepare_image_tensor(condition_image).to(self.device, dtype=self.weight_dtype)
        mask_t = _prepare_mask_tensor(mask).to(self.device, dtype=self.weight_dtype)

        masked_image = img_t * (mask_t < 0.5)
        masked_latent = self._encode_vae(masked_image)
        condition_latent = self._encode_vae(cond_t)
        mask_latent = F.interpolate(mask_t, size=masked_latent.shape[-2:], mode="nearest")
        del img_t, cond_t, mask_t

        masked_latent_concat = torch.cat([masked_latent, condition_latent], dim=concat_dim)
        mask_latent_concat = torch.cat([mask_latent, torch.zeros_like(mask_latent)], dim=concat_dim)
        latents = randn_tensor(
            masked_latent_concat.shape,
            generator=generator,
            device=self.device,
            dtype=self.weight_dtype,
        )

        self.noise_scheduler.set_timesteps(num_inference_steps, device=self.device)
        timesteps = self.noise_scheduler.timesteps
        latents = latents * self.noise_scheduler.init_noise_sigma

        do_cfg = guidance_scale > 1.0
        if do_cfg:
            masked_latent_concat = torch.cat(
                [
                    torch.cat([masked_latent, torch.zeros_like(condition_latent)], dim=concat_dim),
                    masked_latent_concat,
                ]
            )
            mask_latent_concat = torch.cat([mask_latent_concat] * 2)

        step_params = set(inspect.signature(self.noise_scheduler.step).parameters.keys())
        extra_kwargs: dict[str, Any] = {}
        if "eta" in step_params:
            extra_kwargs["eta"] = eta
        if "generator" in step_params and generator is not None:
            extra_kwargs["generator"] = generator

        for t in timesteps:
            latent_in = torch.cat([latents] * 2) if do_cfg else latents
            latent_in = self.noise_scheduler.scale_model_input(latent_in, t)
            unet_in = torch.cat([latent_in, mask_latent_concat, masked_latent_concat], dim=1)
            noise_pred = self.unet(
                unet_in,
                t.to(self.device),
                encoder_hidden_states=None,
                return_dict=False,
            )[0]
            if do_cfg:
                uncond, cond = noise_pred.chunk(2)
                noise_pred = uncond + guidance_scale * (cond - uncond)
            latents = self.noise_scheduler.step(noise_pred, t, latents, **extra_kwargs).prev_sample

        return self._decode_vae_safe(latents)


def _clear_cuda() -> None:
    gc.collect()
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def _resolve_dtype(precision: str) -> torch.dtype:
    p = (precision or "fp16").lower().strip()
    if p == "bf16" and torch.cuda.is_available() and torch.cuda.is_bf16_supported():
        return torch.bfloat16
    if p == "fp32":
        return torch.float32
    return torch.float16


def _load_models(mixed_precision: str = "fp16"):
    global _pipe, _parser, _pipe_dtype
    if _parser is None:
        _parser = FashnHumanParser(device="cpu")

    target_dtype = _resolve_dtype(mixed_precision)
    if _pipe is None or _pipe_dtype != target_dtype:
        _pipe = None
        _clear_cuda()
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _pipe = CatVTONWrapperPipeline(
            base_ckpt=BASE_INPAINT_REPO,
            vae_ckpt=VAE_REPO,
            attn_ckpt=ATTN_REPO,
            attn_version=ATTN_VERSION,
            weight_dtype=target_dtype if device == "cuda" else torch.float32,
            device=device,
        )
        _pipe_dtype = target_dtype
    return _pipe, _parser


def _verify_token(x_worker_token: str = Header(default="")) -> None:
    if not WORKER_TOKEN:
        return
    if not hmac.compare_digest((x_worker_token or "").strip().encode("utf-8"), WORKER_TOKEN.encode("utf-8")):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid X-Worker-Token")


def _normalize_category(category: str) -> str:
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


def _build_auto_mask(parser: FashnHumanParser, raw_person: Image.Image, category: str) -> Image.Image:
    """
    Generate binary clothing mask (255 = replace, 0 = keep) from fashn-human-parser.
    Class IDs: 1=face, 2=hair, 3=top, 4=dress, 5=skirt, 6=pants, 7=belt, 9=hat,
               11=glasses, 13=hands, 15=feet, 16=torso, 17=jewelry.
    """
    seg = parser.predict(np.array(raw_person))
    h, w = seg.shape
    cat = _normalize_category(category)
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
            y_end = min(h, int(ys.max()) + int(h * 0.20))
            x_start = max(0, int(xs.min()) - int(w * 0.04))
            x_end = min(w, int(xs.max()) + int(w * 0.04))
            mask[int(ys.max()) : y_end, x_start:x_end] = 255
    mask = cv2.dilate(mask, np.ones((15, 15), np.uint8), iterations=1)
    mask[np.isin(seg, [1, 2, 9, 11, 13, 15, 17])] = 0
    return Image.fromarray(mask).convert("L")


_jobs: dict[str, dict[str, Any]] = {}


def _execute_tryon(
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
    raw_person = (ImageOps.exif_transpose(p_open) or p_open).convert("RGB")
    g_open = Image.open(BytesIO(garment_bytes))
    raw_garment = (ImageOps.exif_transpose(g_open) or g_open).convert("RGB")

    if mask_bytes:
        m_open = Image.open(BytesIO(mask_bytes))
        raw_mask = (ImageOps.exif_transpose(m_open) or m_open).convert("L")
    else:
        raw_mask = None

    canvas_size = (768, 1024) if resolution == "720p" else (576, 768)
    actual_seed = seed if seed >= 0 else int(time.time()) % (2**31)

    t0 = time.monotonic()
    with _gpu_lock:
        pipe, parser = _load_models(mixed_precision)
        if raw_mask is None:
            raw_mask = _build_auto_mask(parser, raw_person, category)
        elif raw_mask.size != raw_person.size:
            raw_mask = raw_mask.resize(raw_person.size, Image.Resampling.NEAREST)

        if mask_grow != 0:
            m_t = to_tensor(raw_mask)
            m_t = expand_mask_tensor(m_t, int(mask_grow), 0)
            raw_mask = to_pil_image(m_t[0].clamp(0.0, 1.0)).convert("L")

        person_pad, bbox = resize_and_padding_image(raw_person, canvas_size)
        garment_pad, _ = resize_and_padding_image(raw_garment, canvas_size)
        mask_pad, _ = resize_and_padding_image(raw_mask.convert("RGB"), canvas_size)
        mask_pad_l = mask_pad.convert("L")
        mask_proc = VaeImageProcessor(
            vae_scale_factor=8, do_normalize=False, do_binarize=True, do_convert_grayscale=True
        )
        mask_blurred = mask_proc.blur(mask_pad_l, blur_factor=9)

        gen_dev = "cuda" if torch.cuda.is_available() else "cpu"
        gen = torch.Generator(device=gen_dev).manual_seed(actual_seed)

        out_pad = pipe(
            image=person_pad,
            condition_image=garment_pad,
            mask=mask_blurred,
            num_inference_steps=max(10, min(steps, 80)),
            guidance_scale=float(cfg),
            generator=gen,
        )
        restored = restore_padding_image(out_pad, raw_person.size, bbox)
        _clear_cuda()

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    if np.asarray(restored).max() < 2:
        raise RuntimeError("CatVTON VAE produced an empty image.")

    restored.thumbnail((720, 720) if resolution == "480p" else (1536, 1536), Image.Resampling.LANCZOS)
    buf = BytesIO()
    restored.save(buf, format="JPEG", quality=95, subsampling=0)
    return buf.getvalue(), elapsed_ms, "comfyui-catvton-wrapper"


@app.get("/health")
def health(x_worker_token: str = Header(default="")):
    _verify_token(x_worker_token)
    vram_gb = (
        round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2)
        if torch.cuda.is_available()
        else 0.0
    )
    return {
        "status": "healthy",
        "service": "vestiai-catvton-worker",
        "engine": "catvton-wrapper-direct",
        "model": "comfyui-catvton-wrapper",
        "device": "cuda" if torch.cuda.is_available() else "cpu",
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
        "vram_gb": vram_gb,
    }


@app.post("/tryon", dependencies=[Depends(_verify_token)])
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
        jpeg_bytes, elapsed_ms, model_name = _execute_tryon(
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


@app.post("/tryon/async", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(_verify_token)])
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
    if len(_jobs) > 20:
        for old_id in list(_jobs.keys())[:-10]:
            _jobs.pop(old_id, None)
    _jobs[job_id] = {"status": "processing"}

    def _run():
        try:
            jpeg_bytes, elapsed_ms, model_name = _execute_tryon(
                p_bytes,
                g_bytes,
                m_bytes,
                category,
                resolution,
                mask_grow,
                mixed_precision,
                steps,
                cfg,
                seed,
            )
            _jobs[job_id] = {
                "status": "completed",
                "data": jpeg_bytes,
                "elapsed_ms": elapsed_ms,
                "model_name": model_name,
            }
        except Exception as exc:
            _jobs[job_id] = {"status": "failed", "detail": f"{type(exc).__name__}: {exc}"}

    threading.Thread(target=_run, daemon=True).start()
    return {"job_id": job_id, "status": "processing"}


@app.get("/tryon/status/{job_id}", dependencies=[Depends(_verify_token)])
def tryon_status(job_id: str):
    job = _jobs.get(job_id)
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


if __name__ == "__main__":
    _load_models("fp16")
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8001")), log_level="warning")
