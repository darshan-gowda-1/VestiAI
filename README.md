# VestiAI — AI Virtual Try-On Platform (`ComfyUI_CatVTON_Wrapper`)

> Upload your photo. Pick a garment (plus optional mask & wrapper tuning). Generate photorealistic virtual try-on previews powered exclusively by [`chflame163/ComfyUI_CatVTON_Wrapper`](https://github.com/chflame163/ComfyUI_CatVTON_Wrapper).

## Architecture

```
Next.js 16 Frontend (apps/web)
        │ REST API
FastAPI Backend (apps/api)
├── Auth · Uploads (person / garment / mask) · Try-On Jobs · Products
└── CatVTONRemoteProvider
      ├── Direct PyTorch Kaggle / Colab Worker (infra/catvton/)
      └── ComfyUI Server HTTP Bridge (infra/comfyui/)
```

## Quick Start

1. **Configure `.env`**: copy `.env.example` to `.env` if needed (defaults to local SQLite + local disk storage in dev).
2. **Backend** (`apps/api`):
   ```bash
   cd apps/api
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
3. **Frontend** (`apps/web`):
   ```bash
   cd apps/web
   npm install
   npm run dev
   ```
4. **Connect GPU (`chflame163/ComfyUI_CatVTON_Wrapper`)**:
   - **Kaggle / Colab 1-Cell PyTorch Worker**: copy `infra/catvton/kaggle_catvton_wrapper_cell.py` into a Kaggle (`GPU T4 x2` + `Internet On`) or Colab (`T4 GPU`) cell, run it, and paste the **Tunnel URL** & **Worker Token** into **Studio → Connect CatVTON GPU**.
   - **ComfyUI Server Bridge**: expose your ComfyUI server (`http://127.0.0.1:8188` with `ComfyUI_CatVTON_Wrapper` installed) via Cloudflare Tunnel / HTTPS and connect it directly in Studio. See `infra/comfyui/README.md`.
