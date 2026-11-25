# VestiAI Project State

## Current Focus
Phase 1–8 Completed — Free Open VTON Studio Ready (`STORY-001` through `STORY-007` passing)

## Phase History
- **Phase 1 (Project Foundation)**: Monorepo initialized (`apps/web`, `apps/api`), Docker Compose & deployment manifests created, documentation complete.
- **Phase 2 (Design & Frontend)**: Luxury fashion atelier UI built (`/`, `/studio`, `/live`, `/products`, `/dashboard`, `/login`, `/register`, `/how-it-works`, `/privacy`, `/terms`).
- **Phase 3–6 (Backend, Storage, Queue & Providers)**: Portable SQLAlchemy models (SQLite local dev + PostgreSQL prod), EXIF-stripped local/R2 storage, FastAPI BackgroundTasks + Celery worker, and `FreeVTONProvider` (`IDM-VTON`, `OOTDiffusion`, `FASHN-VTON-1.5`) as zero-key default with optional `GeminiProvider` and `DecartProvider`.
- **Phase 7–8 (Verification & Live Mirror)**: Added free Webcam Capture Fitting Mode on `/live`, verified 23/23 pytest tests, 0 ESLint errors, clean Next.js build across 14 routes, and real image generation from live Hugging Face Open VTON Spaces.

## Active Configuration
- **Default AI Provider**: `free_vton` (`IDM-VTON / OOTDiffusion`, \$0.00, no API keys required).
- **Optional Upgrades**: Set `HF_TOKEN` (dedicated Hugging Face ZeroGPU quota), `GEMINI_API_KEY` (Google AI Studio free tier), or `DECART_API_KEY` (real-time WebRTC Mirror streaming) in `.env`.
