# VestiAI Project State

## Current Focus
Phase 1–8 Completed — Quality-Upgraded Category-Specialized Free VTON Studio (`STORY-001` through `STORY-008` passing)

## Phase History
- **Phase 1–7**: Monorepo, luxury editorial UI, portable SQLite/PostgreSQL ORM, EXIF-stripped local/R2 storage, guest + JWT auth, Free Webcam Capture Mirror, and Lookbook Archive.
- **Phase 8 (VTON Quality Upgrade — STORY-008)**:
  - **Outerwear / Jackets / Blazers / Trenches**: `BoyuanJiang/FitDiT` with `offset_bottom=195` so coats & blazers drape naturally past the belt line without waist clipping.
  - **Shirts & Knitwear**: `yisol/IDM-VTON` (35 steps) with clean garment-only descriptions and automatic aspect-ratio crop protection.
  - **Dresses & Bottoms**: `BoyuanJiang/FitDiT` (`Dresses` / `Lower-body`) -> `franciszzj/Leffa` -> `OOTDiffusion-DC` -> `FASHN-VTON-1.5`.
  - **Chroma & Detail**: Crisp `4:4:4` (`subsampling=0`, `quality=95`) JPEG formatting + optional `garment_note` styling field in Studio.

## Active Configuration
- **Default AI Provider**: `free_vton` (`fitdit / idm-vton`, `$0.00`, zero keys required).
- **Optional Keys**: `HF_TOKEN` (dedicated ZeroGPU quota), `GEMINI_API_KEY` (Google AI Studio), or `DECART_API_KEY` (live WebRTC Mirror).
