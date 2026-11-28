# Project: VestiAI

## Vision
VestiAI is an AI-powered virtual try-on e-commerce platform powered exclusively by **CatVTON (`chflame163/ComfyUI_CatVTON_Wrapper` / `zhengchong/CatVTON`)** executing remotely on Kaggle / Google Colab T4 GPUs or an external ComfyUI instance via Cloudflare Tunnel.

## Product Boundary
- Still-image virtual try-on ONLY powered by `ComfyUI_CatVTON_Wrapper` (`CatVTONPipeline` + SD1.5 Inpainting UNet + `sd-vae-ft-mse` + `mix-48k-1024` attention weights)
- NO legacy third-party VTON models (CatVTON-Flux, FASHN-VTON, FitDiT, IDM-VTON, Leffa, OOTDiffusion, Gemini, Decart removed)
- Results presented as AI-generated previews, NOT guaranteed product replicas

## Architecture
```
Customer Browser (Next.js 16 on Vercel)
        │
        ▼
   FastAPI Backend (apps/api)
   ┌─────────┬──────────┬──────────┐
   │  Auth   │ Uploads  │ Try-On   │  (Person, Garment & Optional Mask)
   │ Service │ Service  │ Service  │
   └────┬────┴────┬─────┴────┬─────┘
        │         │          │
   SQLite/PG  Local/R2  Try-On Worker ──► CatVTONRemoteProvider
                                              ├── Direct PyTorch Worker (/tryon/async on Kaggle/Colab)
                                              └── ComfyUI HTTP Bridge (/upload/image + /prompt + /history + /view)
```

## Tech Stack
| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 16 + TypeScript + Tailwind CSS |
| Backend | Python 3.13 + FastAPI + Pydantic v2 |
| Database | SQLite (local dev) / PostgreSQL + SQLAlchemy 2.0 + Alembic |
| AI Model | `chflame163/ComfyUI_CatVTON_Wrapper` (`zhengchong/CatVTON` + `stable-diffusion-inpainting` + `sd-vae-ft-mse`) |
| Execution Target | External Kaggle / Google Colab GPU (Direct PyTorch Worker or ComfyUI Server Bridge) |
| Masking | Automatic category garment masking (`fashn-human-parser` CPU / ComfyUI mask nodes) + optional custom mask upload |
| Image Storage | Local Disk (dev) / Cloudflare R2 (prod) |
| Auth | JWT-based (bcrypt password hashing + guest sessions) |
