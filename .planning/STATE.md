# VestiAI Project State

## Current Focus
Phase 12 (Completed) — Removed all `CatVTON` / `ComfyUI` fashion model code and integrated `franciszzj/Leffa` (External Kaggle/Colab GPU Worker with VITON-HD + DressCode auto-routing).

## Verification Summary
- `pyrefly check`: `0` errors across the entire project
- `pytest apps/api/tests -q`: `18` passed
- Frontend `next typegen`, `tsc --noEmit`, `eslint` (`0` errors), and `next build` (`13/13` static pages) passed

## Active Configuration
- **AI Provider**: `leffa_remote` (`franciszzj/Leffa`: `virtual_tryon.pth` VITON-HD + `virtual_tryon_dc.pth` DressCode + DensePose + OpenPose + HumanParsing), or `mock` strictly under pytest.
- **Masking & Tuning**: Automatic Leffa agnostic masking + optional custom mask PNG upload, `leffa_model_type` (`auto`/`viton_hd`/`dress_code`), `ref_acceleration`, `repaint`, `steps`, `scale`, and `seed`.
