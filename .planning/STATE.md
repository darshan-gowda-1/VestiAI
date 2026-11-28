# VestiAI Project State

## Current Focus
Phase 11 (Completed) — Removed all past models (`CatVTON-Flux`, `FASHN-VTON`, `FitDiT`, `IDM-VTON`, `Leffa`, `OOTDiffusion`, `Gemini`, `Decart`) and integrated `chflame163/ComfyUI_CatVTON_Wrapper` (Direct Kaggle/Colab PyTorch Worker + ComfyUI HTTP Bridge).

## Verification Summary
- Backend pytest: 20 passed (`apps/api/tests/`)
- Frontend Next.js typegen, `tsc --noEmit`, `eslint` (0 errors), and `next build` (13/13 static pages) passed
- Notebook & Python AST verification (`kaggle_catvton_wrapper_cell.py`, `catvton_wrapper_server.py`, `VestiAI_CatVTON_Wrapper_GPU.ipynb`, `list_workflow_nodes.py`) passed
- Local servers running and responding HTTP 200 on `127.0.0.1:8000/health`, `127.0.0.1:8000/api/v1/system/status`, and `127.0.0.1:3000/studio`

## Active Configuration
- **AI Provider**: `catvton_remote` (`ComfyUI_CatVTON_Wrapper`: `CatVTONPipeline` + `stable-diffusion-v1-5/stable-diffusion-inpainting` + `stabilityai/sd-vae-ft-mse` + `zhengchong/CatVTON` `mix-48k-1024`), or `mock` strictly under pytest.
- **Masking**: Automatic category garment segmentation + optional custom mask PNG upload & `mask_grow`/`steps`/`cfg`/`precision`/`seed` tuning.
