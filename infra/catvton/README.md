# VestiAI — `chflame163/ComfyUI_CatVTON_Wrapper` GPU Integration

All legacy models (`CatVTON-Flux`, `FASHN-VTON`, `FitDiT`, `IDM-VTON`, `Leffa`, `OOTDiffusion`, `Gemini`, `Decart`) have been removed. VestiAI now runs exclusively on **`ComfyUI_CatVTON_Wrapper`** (`zhengchong/CatVTON` + `stable-diffusion-v1-5/stable-diffusion-inpainting` + `stabilityai/sd-vae-ft-mse`).

---

## Option 1 — Direct PyTorch Kaggle / Google Colab Worker (Recommended, Zero ComfyUI Setup)

Executes the exact `ComfyUI_CatVTON_Wrapper` pipeline (`CatVTONPipeline`, `SkipAttnProcessor`, `resize_and_padding_image`, `restore_padding_image`, `expand_mask`, `blur=9`) with optional uploaded masks or automatic CPU clothing segmentation (`fashn-human-parser`). Fits comfortably in **~6.5 GB VRAM** on free Kaggle / Colab **T4 GPU** in ~15–25s.

### Single-Cell Copy-Paste (`kaggle_catvton_wrapper_cell.py`)
1. Open **Kaggle Notebooks** (`kaggle.com/code` -> New Notebook):
   - Right panel → **Notebook options** → **Accelerator**: `GPU T4 x2` (or `GPU T4`)
   - **Internet**: `On`
   *(Or on Google Colab: **Runtime → Change runtime type → T4 GPU**)*
2. Copy the entire contents of `infra/catvton/kaggle_catvton_wrapper_cell.py` into one code cell and click **Run**.
3. Copy the printed **Tunnel URL** (`https://....trycloudflare.com`) and **Worker Token** into **VestiAI Studio → Connect CatVTON GPU**.

### Notebook Upload (`VestiAI_CatVTON_Wrapper_GPU.ipynb`)
Upload `infra/catvton/VestiAI_CatVTON_Wrapper_GPU.ipynb` directly to Google Colab or Kaggle, enable GPU, and **Run all**.

---

## Option 2 — ComfyUI Server HTTP Bridge (`infra/comfyui/`)

If you run full ComfyUI + `ComfyUI_CatVTON_Wrapper` (exposed over Cloudflare Tunnel / HTTPS / LAN):
1. Paste your ComfyUI server URL (e.g. `https://xxxx.trycloudflare.com` or `http://127.0.0.1:8188`) into VestiAI Studio → **Connect CatVTON GPU**.
2. VestiAI automatically detects ComfyUI via `/system_stats`, validates `CatVTONWrapper` in `/object_info/CatVTONWrapper`, patches inputs via `infra/comfyui/workflows/node_map.json`, queues `/prompt`, polls `/history/{prompt_id}`, and retrieves outputs from `/view`.
3. See `infra/comfyui/README.md` for workflow customization (`list_workflow_nodes.py` and setup scripts).
