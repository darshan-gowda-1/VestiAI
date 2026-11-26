# VestiAI Project State

## Current Focus
Phase 1–9 Completed — Full Free Open VTON + Google Colab External GPU Bridge Ready (`STORY-001` through `STORY-009` passing)

## Phase History
- **Phase 1–8**: Monorepo, luxury editorial UI, portable SQLite/PostgreSQL ORM, EXIF-stripped local/R2 storage, guest + JWT auth, Free Webcam Capture Mirror, Lookbook Archive, and Category-Specialized Free Open VTON (`FitDiT` + `IDM-VTON` + `Leffa` + `OOTDiffusion`).
- **Phase 9 (External GPU Bridge — STORY-009)**:
  - Ready-to-run Google Colab notebook (`infra/colab/VestiAI_External_GPU_Worker.ipynb`) and standalone CUDA FastAPI server (`infra/colab/gpu_worker_server.py`) hosting **FASHN VTON v1.5** (maskless pixel-space) via free Cloudflare Quick Tunnel.
  - Runtime `POST/DELETE /api/v1/system/remote-gpu` endpoints + Studio **Connect Colab GPU** drawer for instant zero-restart GPU offloading with graceful fallback.

## Active Configuration
- **Default AI Provider**: `free_vton` (`fitdit / idm-vton`), or `remote_gpu` (`colab:fashn-vton-1.5`) immediately whenever a Colab/Cloud GPU worker is connected.
- **Optional Keys**: `HF_TOKEN`, `GEMINI_API_KEY`, `REMOTE_GPU_URL` / `REMOTE_GPU_TOKEN`, or `DECART_API_KEY`.
