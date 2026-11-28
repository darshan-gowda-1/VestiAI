# VestiAI System Architecture

## Overview
VestiAI executes virtual try-on exclusively through **`chflame163/ComfyUI_CatVTON_Wrapper`** (`zhengchong/CatVTON` `mix-48k-1024` + `stable-diffusion-v1-5/stable-diffusion-inpainting` + `stabilityai/sd-vae-ft-mse`).

## AI Execution Modes (`RemoteGPUProvider` / `CatVTONRemoteProvider`)
1. **Direct PyTorch Worker (`infra/catvton/`)** — Kaggle / Colab GPU single-cell launcher running `CatVTONWrapperPipeline` (`SkipAttnProcessor`, `resize_and_padding_image`, `restore_padding_image`, `expand_mask`, `blur=9`, `fashn-human-parser` automatic CPU masking or custom uploaded `mask_image`) over `/tryon/async` + `/tryon/status/{job_id}`.
2. **ComfyUI HTTP Bridge (`infra/comfyui/` & `comfyui_bridge.py`)** — Connects to any ComfyUI instance with `CatVTONWrapper` installed via `/system_stats`, `/object_info/CatVTONWrapper`, `/upload/image`, `/prompt`, `/history/{prompt_id}`, and `/view`.

Only `MockProvider` exists alongside `CatVTONRemoteProvider` strictly for isolated automated pytest suites when `ALLOW_MOCK_PROVIDER=true`.
