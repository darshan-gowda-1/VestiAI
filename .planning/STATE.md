# VestiAI Project State

## Current Focus
Phase 17 (Completed) — Executed the **VestiAI Project Audit and Advancement Plan**: added pre-flight GPU checks, try-on job & order cancellation with atomic stock restocking, server-computed `8.5%` tax & `simulated_confirmed` order lifecycle, garment measurement size charts, guest-to-user cart/wishlist merge, transparent capability labeling across AI try-on / SVD-XT vs Browser Motion Preview / simulated checkout / prototype fit heuristic, professor demo script (`docs/PROFESSOR_DEMO_SCRIPT.md`), and verification report (`docs/VERIFICATION_REPORT.md`).

## Verification Summary
- `pyrefly check apps/api infra/leffa/leffa_worker_server.py infra/leffa/kaggle_leffa_cell.py`: `0` errors
- `pytest apps/api/tests -v`: `19 passed in 7.75s`
- Clean temporary `sqlite+aiosqlite` DB smoke test (`init_db()`): `13` products seeded (`7` men, `6` women)
- `npx next typegen` & `tsc --noEmit`: `0` errors
- `npm run lint`: `0` errors (`33` `@next/next/no-img-element` warnings)
- `npm run build` (`16.4.6` Turbopack): `18/18` routes compiled cleanly

## Active Configuration
- **Theme**: Obsidian Atelier — Warm Ivory (`#F5F1E8`), Deep Charcoal (`#151515`), Muted Champagne (`#C6A875`), Taupe (`#B7A99A`), plus Obsidian Noir dark toggle.
- **Departments**: Dedicated Men's Wear (`7` garments) and Women's Wear (`6` garments) across `/products`, `/products/[id]`, `/studio`, `/live`, and Homepage.
- **3D Engine**: Three.js (`AtelierHero3D` flowing cloth wave + `Garment3DShowcase` interactive orbital stage) with restrained cinematic motion.
- **AI Engine**: `franciszzj/Leffa` (VITON-HD + DressCode) + Hybrid SVD-XT / Canvas 60FPS Image-to-Live-Video Transitions with explicit mode telemetry.
