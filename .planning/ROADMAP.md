# VestiAI Roadmap

## Phase 1–10: Historical Foundation (Superseded)
- Monorepo, Next.js 16 editorial UI, FastAPI + SQLAlchemy 2.0 backend, uploads, auth, tests.
- Previous multi-model providers (`CatVTON-Flux`, `FASHN-VTON`, `FitDiT`, `IDM-VTON`, `Leffa`, `OOTDiffusion`, `Gemini`, `Decart`) removed in Phase 11 per architecture consolidation.

## Phase 11: Complete Consolidation on `chflame163/ComfyUI_CatVTON_Wrapper` (Completed)
- [x] 11.1 Remove all legacy AI providers, Realtime Decart routes/SDK, and old Colab/Flux/FASHN workers
- [x] 11.2 Build Direct PyTorch `ComfyUI_CatVTON_Wrapper` Kaggle/Colab worker (`infra/catvton/`) with auto category masking + custom mask support + `mask_grow`/`steps`/`cfg`/`precision`
- [x] 11.3 Build ComfyUI HTTP Bridge + workflow patching (`infra/comfyui/` & `apps/api`) adapted from `catvton_anywear_integration.zip`
- [x] 11.4 Integrate unified `RemoteCatVTONProvider`, `/uploads/mask`, Try-On parameter schema, Studio UI controls, and clean Live Mirror
- [x] 11.5 Update unit/E2E tests, docs, README, and run full backend + frontend quality verification gates
