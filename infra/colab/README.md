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
1. Open either notebook in **Google Colab** (`colab.research.google.com`).
2. Set **Runtime -> Change runtime type -> T4 / L4 / A100 GPU**.
3. Run all cells; copy the printed **Tunnel URL** (`https://....trycloudflare.com`) and **Worker Token**.
4. Open **http://localhost:3000/studio** -> click **Connect Colab GPU** -> paste URL & Token -> click **Connect GPU**.
   - Check **External GPU Only (no cloud Space fallback)** if you want jobs to run strictly on your connected External GPU rather than falling back when Colab disconnects.
