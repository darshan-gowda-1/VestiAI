# VestiAI Project State

## Current Focus
Phase 1–10 Completed — Free Open VTON + Google Colab External GPU (`CatVTON-Flux` & `FASHN-VTON-1.5`) (`STORY-001` through `STORY-010` passing)

## Phase History
- **Phase 1–9**: Monorepo, luxury editorial UI, portable SQLite/PostgreSQL ORM, EXIF-stripped local/R2 storage, guest + JWT auth, Free Webcam Capture Mirror, Lookbook Archive, Category-Specialized Free Open VTON (`FitDiT` + `IDM-VTON` + `Leffa`), and External GPU Bridge (`FASHN VTON v1.5`).
- **Phase 10 (CatVTON-Flux Integration — STORY-010)**:
  - `infra/colab/VestiAI_CatVTON_Flux_GPU_Worker.ipynb` and `infra/colab/catvton_flux_worker.py` integrating `nftblackmagic/catvton-flux` (`4-bit` on T4 / `bf16` on L4-A100) + `fashn-human-parser` auto clothing masks.
  - 300s backend/frontend timeouts and Studio UI selector docs.

## Active Configuration
- **Default AI Provider**: `free_vton` (`fitdit / idm-vton`), or `remote_gpu` (`colab:catvton-flux-beta` / `colab:catvton-flux-4bit` / `colab:fashn-vton-1.5`) immediately when connected from Studio.
- **Optional Keys**: `HF_TOKEN` (required in Colab for gated `FLUX.1-dev` in CatVTON-Flux), `GEMINI_API_KEY`, `REMOTE_GPU_URL` / `REMOTE_GPU_TOKEN`, or `DECART_API_KEY`.
