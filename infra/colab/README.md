# VestiAI External GPU Workers (Google Colab / Kaggle / RunPod / Cloud CUDA)

VestiAI **never loads heavy diffusion weights or PyTorch inference models on your laptop**.
All image generation executes remotely — either via the default free cloud router (`FreeVTONProvider`) or on **your own dedicated Google Colab / Cloud GPU** using one of the workers below.

---

## Option A — CatVTON-Flux (`nftblackmagic/catvton-flux`) — Highest Realism (`FLUX.1-Fill`)
- **Notebook**: `VestiAI_CatVTON_Flux_GPU_Worker.ipynb`
- **Standalone Script**: `catvton_flux_worker.py`
- **How it works**:
  - Uses `fashn-human-parser` to automatically mask only the target garment area (with downward hip expansion on jackets/blazers so outerwear is never cropped at the belt).
  - On `< 22 GB` GPUs (free Colab **T4 15 GB**): automatically loads 4-bit quantized `yachty66/4-bit-quantized-catvton-flux` + 4-bit `T5EncoderModel` + CPU offload + VAE tiling so it fits safely within Colab's 12.7 GB system RAM and 15 GB VRAM.
  - On `>= 22 GB` GPUs (Colab **L4 / A100**, RunPod **RTX 4090 / A100**): automatically loads full `bfloat16` `xiaozaa/catvton-flux-beta` at up to `768x1024`.
- **Prerequisite**:
  1. Visit `https://huggingface.co/black-forest-labs/FLUX.1-dev` and click **Agree and access repository**.
  2. Create a read-only token at `https://huggingface.co/settings/tokens` and paste it into `HF_TOKEN` in Cell 1.

---

## Option B — FASHN VTON v1.5 (`fashn-AI/fashn-vton-1.5`) — Fast, Ungated, Zero HF Token
- **Notebook**: `VestiAI_External_GPU_Worker.ipynb`
- **Standalone Script**: `gpu_worker_server.py`
- **How it works**:
  - Apache-2.0 open weights (~2 GB download), maskless pixel-space inference (`segmentation_free=True`), runs in ~15–20 seconds per try-on on a free Google Colab T4 GPU with **no Hugging Face token needed**.

---

## Connecting Colab to VestiAI Studio

> **Important:** Never copy-paste raw `.ipynb` file text into a Colab code cell (`NameError: name 'null' is not defined`). Either upload the `.ipynb` file OR paste one of the single-cell `.py` scripts below:

- **Method 1 — Upload Notebook**:
  1. Open **Google Colab** (`colab.research.google.com`) → **File → Upload notebook** and select `VestiAI_CatVTON_Flux_GPU_Worker.ipynb` or `VestiAI_External_GPU_Worker.ipynb`.
  2. Set **Runtime → Change runtime type → T4 / L4 / A100 GPU**, click **Runtime → Run all**.
- **Method 2 — Copy & Paste 1-Cell Python Script**:
  1. Open a blank notebook in **Google Colab**, set **Runtime → Change runtime type → T4 GPU**.
  2. Copy all of `colab_catvton_flux_cell.py` (for CatVTON-Flux) or `colab_fashn_vton_cell.py` (ungated FASHN VTON v1.5) and paste into a single code cell, then press Run.

Once Cell 3 / the script finishes:
1. Copy the printed **Tunnel URL** (`https://....trycloudflare.com`) and **Worker Token** (do not paste your `colab.research.google.com` browser URL).
2. Open **http://localhost:3000/studio** -> click **Connect Colab GPU** -> paste URL & Token -> click **Connect GPU**.
   - Check **External GPU Only (strict mode — do not fall back to public Hugging Face Spaces if Colab disconnects)** to guarantee jobs execute exclusively on your connected External GPU.
