# Project: VestiAI

## Vision
VestiAI is an AI-powered virtual try-on e-commerce platform powered exclusively by **Leffa (`franciszzj/Leffa` — Learning Flow Fields in Attention)** executing remotely on Kaggle / Google Colab GPUs via Cloudflare Tunnel.

## Product Boundary
- Still-image virtual try-on ONLY powered by `franciszzj/Leffa` (`LeffaModel` + `LeffaInference` + `LeffaTransform`, `viton_hd` & `dress_code` checkpoints, DensePose + SCHP/Parsing + OpenPose conditioning)
- NO legacy third-party VTON or API models (`CatVTON`, `ComfyUI_CatVTON_Wrapper`, `CatVTON-Flux`, `FASHN-VTON`, `FitDiT`, `IDM-VTON`, `OOTDiffusion`, `Gemini`, `Decart` all removed)
- Results presented as AI-generated previews, NOT guaranteed product replicas

## Architecture
```
Customer Browser (Next.js 16 on Vercel)
        │
        ▼
   FastAPI Backend (apps/api)
   ┌─────────┬──────────┬──────────┐
   │  Auth   │ Uploads  │ Try-On   │  (Person, Garment & Optional Custom Mask)
   │ Service │ Service  │ Service  │
   └────┬────┴────┬─────┴────┬─────┘
        │         │          │
   SQLite/PG  Local/R2  Try-On Worker ──► RemoteLeffaProvider (/tryon/async + /tryon/status/{id})
                                              └── External Kaggle / Colab GPU Worker (franciszzj/Leffa)
```

## Tech Stack
| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 16 + TypeScript + Tailwind CSS |
| Backend | Python 3.13 + FastAPI + Pydantic v2 |
| Database | SQLite (local dev) / PostgreSQL + SQLAlchemy 2.0 + Alembic |
| AI Model | `franciszzj/Leffa` (`virtual_tryon.pth` VITON-HD + `virtual_tryon_dc.pth` DressCode + DensePose + OpenPose + HumanParsing) |
| Execution Target | External Kaggle / Google Colab GPU (1-cell launcher & notebook over Cloudflare Tunnel) |
| Masking | Automatic Leffa agnostic masking (`Parsing` + `OpenPose` + `get_agnostic_mask_hd`/`dc`) + optional custom mask upload |
| Image Storage | Local Disk (dev) / Cloudflare R2 (prod) |
| Auth | JWT-based (bcrypt password hashing + guest sessions) |
