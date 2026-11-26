"""
VestiAI Single-Cell Google Colab Launcher — CatVTON-Flux (nftblackmagic/catvton-flux)

HOW TO USE (Zero .ipynb upload needed):
1. Open https://colab.research.google.com -> New notebook
2. Runtime -> Change runtime type -> T4 / L4 / A100 GPU
3. Paste THIS ENTIRE FILE into a single code cell (do NOT copy raw .ipynb JSON!)
4. Paste your HF_TOKEN below (or leave blank to enter at the prompt) and click Run.
"""
import gc
import getpass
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

HF_TOKEN = ""  # @param {type:"string"}


def _setup_colab():
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError(
            "CUDA GPU not active! In Colab menu click: Runtime -> Change runtime type -> T4 GPU."
        )
    vram = torch.cuda.get_device_properties(0).total_memory / 1e9
    print(f"GPU Ready: {torch.cuda.get_device_name(0)} ({vram:.1f} GB VRAM)")

    token = (HF_TOKEN or os.environ.get("HF_TOKEN") or "").strip()
    if not token:
        token = getpass.getpass(
            "Paste Hugging Face Read Token (accept FLUX.1-dev license first): "
        ).strip()
    if not token:
        raise ValueError(
            "HF_TOKEN is required for CatVTON-Flux. Accept https://huggingface.co/black-forest-labs/FLUX.1-dev and create a token at https://huggingface.co/settings/tokens."
        )
    os.environ["HF_TOKEN"] = token

    print("Installing CatVTON-Flux worker packages (takes ~1-2 min once)...")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-q",
            "git+https://github.com/huggingface/diffusers.git",
            "transformers",
            "accelerate",
            "peft",
            "bitsandbytes",
            "sentencepiece",
            "protobuf",
            "fashn-human-parser",
            "fastapi",
            "uvicorn",
            "python-multipart",
            "opencv-python-headless",
        ],
        check=True,
    )
    if not os.path.exists("/usr/local/bin/cloudflared"):
        subprocess.run(
            [
                "curl",
                "-sL",
                "--output",
                "/usr/local/bin/cloudflared",
                "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
            ],
            check=True,
        )
        subprocess.run(["chmod", "+x", "/usr/local/bin/cloudflared"], check=True)
    importlib.invalidate_caches()
    return token


def _launch_worker(hf_token: str):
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
    from transformers import T5EncoderModel

    worker_token = secrets.token_urlsafe(24)
    app = FastAPI(title="VestiAI CatVTON-Flux GPU Worker", version="1.2.0")
    gpu_lock = threading.Lock()
    state = {"pipe": None, "parser": None, "model_label": "catvton-flux-beta"}

    def get_vram_gb() -> float:
        return round(torch.cuda.get_device_properties(0).total_memory / 1e9, 2) if torch.cuda.is_available() else 0.0

    def load_models():
        if state["parser"] is None:
            state["parser"] = FashnHumanParser()
        if state["pipe"] is None:
            vram_gb = get_vram_gb()
            quantized = vram_gb < 22.0
            dtype = torch.float16 if quantized else torch.bfloat16
            repo = "yachty66/4-bit-quantized-catvton-flux" if quantized else "xiaozaa/catvton-flux-beta"
            state["model_label"] = "catvton-flux-4bit" if quantized else "catvton-flux-beta"

            print(f"Loading {state['model_label']} on {vram_gb:.1f} GB GPU...")
            transformer = FluxTransformer2DModel.from_pretrained(repo, torch_dtype=dtype, token=hf_token)
            if quantized:
                t5_bnb = TransformersBitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_compute_dtype=torch.float16,
                )
                t5 = T5EncoderModel.from_pretrained(
                    "black-forest-labs/FLUX.1-dev",
                    subfolder="text_encoder_2",
                    quantization_config=t5_bnb,
                    torch_dtype=torch.float16,
                    token=hf_token,
                )
                pipe = FluxFillPipeline.from_pretrained(
                    "black-forest-labs/FLUX.1-dev",
                    transformer=transformer,
                    text_encoder_2=t5,
                    torch_dtype=torch.float16,
                    token=hf_token,
                )
                pipe.enable_model_cpu_offload()
            else:
                pipe = FluxFillPipeline.from_pretrained(
                    "black-forest-labs/FLUX.1-dev",
                    transformer=transformer,
                    torch_dtype=torch.bfloat16,
                    token=hf_token,
                )
                pipe.transformer.to(torch.bfloat16)
                if vram_gb >= 38.0:
                    pipe.to("cuda")
                else:
                    pipe.enable_model_cpu_offload()

            pipe.vae.enable_slicing()
            pipe.vae.enable_tiling()
            state["pipe"] = pipe
        return state["pipe"], state["parser"]

    def verify_token(x_worker_token: str = Header(default="")) -> None:
        if not hmac.compare_digest(x_worker_token.encode("utf-8"), worker_token.encode("utf-8")):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid X-Worker-Token")

    def pad_to_canvas(img: Image.Image, target_size: tuple[int, int]):
        tw, th = target_size
        ow, oh = img.size
        scale = min(tw / ow, th / oh)
        nw, nh = max(1, int(round(ow * scale))), max(1, int(round(oh * scale)))
        canvas = Image.new("RGB", (tw, th), (255, 255, 255))
        px, py = (tw - nw) // 2, (th - nh) // 2
        canvas.paste(img.resize((nw, nh), Image.Resampling.LANCZOS), (px, py))
        return canvas, (px, py, px + nw, py + nh)

    def build_clothing_mask(parser: FashnHumanParser, person_canvas: Image.Image, category: str) -> Image.Image:
        seg = parser.predict(np.array(person_canvas))
        h, w = seg.shape
        cat = (category or "jacket").lower().strip()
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

    @app.post("/tryon", dependencies=[Depends(verify_token)])
    def run_tryon(
        person_image: UploadFile = File(...),
        garment_image: UploadFile = File(...),
        category: str = Form("jacket"),
        resolution: str = Form("720p"),
        garment_description: str = Form(""),
        num_timesteps: int = Form(28),
        guidance_scale: float = Form(30.0),
        seed: int = Form(42),
    ):
        raw_p = ImageOps.exif_transpose(Image.open(BytesIO(person_image.file.read()))).convert("RGB")
        raw_g = ImageOps.exif_transpose(Image.open(BytesIO(garment_image.file.read()))).convert("RGB")
        vram = get_vram_gb()
        size = (768, 1024) if (resolution == "720p" and vram >= 20.0) else (576, 768)
        p_canv, box = pad_to_canvas(raw_p, size)
        g_canv, _ = pad_to_canvas(raw_g, size)
        rgb_tf = transforms.Compose([transforms.ToTensor(), transforms.Normalize([0.5], [0.5])])
        m_tf = transforms.Compose([transforms.ToTensor()])

        t0 = time.monotonic()
        with gpu_lock:
            pipe, parser = load_models()
            m_pil = build_clothing_mask(parser, p_canv, category)
            m_ten = m_tf(m_pil)[:1]
            inp = torch.cat([rgb_tf(g_canv), rgb_tf(p_canv)], dim=2)
            ext_m = torch.cat([torch.zeros_like(m_ten), m_ten], dim=2)
            desc = garment_description.strip() or f"{category} garment"
            prompt = (
                "The pair of images highlights a clothing and its styling on a model, high resolution, 4K, 8K; "
                f"[IMAGE1] Detailed product shot of a {desc} "
                "[IMAGE2] The same cloth is worn naturally by the model while keeping face, hair, and background unchanged."
            )
            gen = torch.Generator(device="cuda" if vram >= 38.0 else "cpu").manual_seed(seed)
            with torch.inference_mode():
                out_img = pipe(
                    height=size[1],
                    width=size[0] * 2,
                    image=inp,
                    mask_image=ext_m,
                    num_inference_steps=max(18, min(num_timesteps, 50)),
                    generator=gen,
                    max_sequence_length=512,
                    guidance_scale=guidance_scale,
                    prompt=prompt,
                ).images[0]
            gc.collect()
            torch.cuda.empty_cache()

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        final_img = (
            out_img.crop((size[0], 0, size[0] * 2, size[1]))
            .crop(box)
            .resize(raw_p.size, Image.Resampling.LANCZOS)
        )
        final_img.thumbnail((720, 720) if resolution == "480p" else (1536, 1536), Image.Resampling.LANCZOS)
        buf = BytesIO()
        final_img.save(buf, format="JPEG", quality=95, subsampling=0)
        return Response(
            content=buf.getvalue(),
            media_type="image/jpeg",
            headers={"X-Model-Name": state["model_label"], "X-Generation-Ms": str(elapsed_ms)},
        )

    load_models()
    threading.Thread(
        target=lambda: uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning"),
        daemon=True,
    ).start()

    proc = subprocess.Popen(
        ["/usr/local/bin/cloudflared", "tunnel", "--url", "http://127.0.0.1:8001"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    tunnel_url = None
    t0 = time.time()
    while time.time() - t0 < 45:
        line = proc.stdout.readline()
        if not line and proc.poll() is not None:
            break
        m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line or "")
        if m:
            tunnel_url = m.group(0)
            break

    if not tunnel_url:
        raise RuntimeError("Cloudflare tunnel did not start within 45s. Please re-run this cell.")

    print("=" * 64)
    print("VestiAI CatVTON-Flux GPU Worker is LIVE!")
    print(f"Tunnel URL   : {tunnel_url}")
    print(f"Worker Token : {worker_token}")
    print("Paste these into VestiAI Studio -> Connect Colab GPU!")
    print("=" * 64)
    while proc.poll() is None:
        time.sleep(5)


if __name__ == "__main__":
    _hf = _setup_colab()
    _launch_worker(_hf)
