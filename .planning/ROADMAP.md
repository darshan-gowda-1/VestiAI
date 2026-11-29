# VestiAI Roadmap

## Phase 1–11: Historical Foundation (Superseded)
- Monorepo, Next.js 16 editorial UI, FastAPI + SQLAlchemy 2.0 backend, uploads, auth, tests.
- Previous VTON & API models (`ComfyUI_CatVTON_Wrapper`, `CatVTON`, `CatVTON-Flux`, `FASHN-VTON`, `FitDiT`, `IDM-VTON`, `OOTDiffusion`, `Gemini`, `Decart`) removed in Phase 12 per architecture consolidation.

## Phase 12: Complete Consolidation on `franciszzj/Leffa` (Completed)
- [x] 12.1 Remove all `CatVTON` & `ComfyUI` directories, bridges, workflows, and legacy model references
- [x] 12.2 Build External Kaggle/Colab `franciszzj/Leffa` GPU worker (`infra/leffa/`) with auto `viton_hd`/`dress_code` routing, DensePose, agnostic masking, custom mask upload, `ref_acceleration`, `repaint`, `steps`, `scale`, `seed`
- [x] 12.3 Build `RemoteLeffaProvider` (`apps/api/app/providers/remote_gpu.py`) and clean `factory.py`, `system.py`, `tryon_worker.py`, `schemas/all.py`, and `tryons.py`
- [x] 12.4 Update `TryOnStudio.tsx`, `LiveMirror.tsx`, marketing pages, `shared-types`, `api.ts`, `README.md`, and `docs/` exclusively for `franciszzj/Leffa`
- [x] 12.5 Update pytest suites, run `pyrefly check`, `tsc`, `eslint`, `next build`, `pytest`, and verify live servers
