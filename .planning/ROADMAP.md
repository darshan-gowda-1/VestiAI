# VestiAI Roadmap

## Phase 1–12: Foundation & `franciszzj/Leffa` Consolidation (Completed)
- Monorepo, Next.js 16 + FastAPI + SQLAlchemy 2.0, uploads, auth, exclusive `franciszzj/Leffa` Kaggle/Colab GPU worker integration, Pyrefly + pytest + Next.js verification.

## Phase 13: Rich Catalogue, E-Commerce Backend & Explainability/I2V Worker (Completed)
- [x] STORY-021: Generated studio apparel photography (`garment-trousers.png`, `garment-silk-blouse.png`, `garment-tee.png`, `garment-gown.png`, `garment-skirt.png`, `garment-leather-jacket.png`, `garment-overcoat.png`, `garment-wide-trousers.png`), expanded SQLAlchemy models (`Product` variants/specs/reviews, `CartItem`, `WishlistItem`, `Order`, `OrderItem`, `TryOnResult` video/explainability/metrics), and seeded 13 garments across all 6 categories.
- [x] STORY-022: Implemented `/cart`, `/wishlist`, `/orders`, `/products/{id}/reviews`, `/tryons/{id}/animate` (Hybrid I2V), `/analytics/overview`, real Pillow `compute_preservation_metrics` (SSIM/PSNR), and upgraded `infra/leffa/` worker to emit DensePose/Mask previews and optional SVD-XT `/animate`.

## Phase 14: Obsidian Noir & Champagne Gold Luxury Theme + Three.js 3D Animations (Completed)
- [x] STORY-023: Installed `three` & `@types/three`, implemented `ThemeProvider` (Obsidian Noir `#09090B` & Champagne Gold `#D4AF75` default + Warm Ivory light toggle), Three.js `AtelierHero3D` flowing silk mesh & `Garment3DShowcase` interactive 360° orbital stage, and redesigned Homepage, `Navbar`, and `Footer`.

## Phase 15: Full Storefront UI, Try On Anywhere, Image-to-Video & Research Lab (Completed)
- [x] STORY-024: Built `StoreProvider`, upgraded `/products`, `/products/[id]` detail page with 3D orbit toggle & Smart Size Recommender, `CartDrawer`, `/wishlist`, `/checkout` (`ATELIER20`), `/orders`, and global `TryOnAnywhereModal`.
- [x] STORY-025: Built `ImageToVideoPlayer` (GPU SVD-XT MP4 + 60FPS WebGL/Canvas morph/runway/orbit/breeze transition + `.webm` export), upgraded `LiveMirror.tsx` with torso guide + Auto-Fit loop + live blend, added X-Ray Explainability Inspector to `TryOnStudio.tsx`, and built `/analytics` ML Research Lab.

## Phase 16: Verification, Documentation & Quality Gate (Completed)
- [x] STORY-026: Expanded pytest suite (`19` passed), `pyrefly check` (`0` errors), `tsc --noEmit` (`0` errors), `eslint` (`0` errors), `next build` (`18/18` routes built), updated `README.md`, and verified live FastAPI (`:8000`) & Next.js (`:3000`) HTTP routes.
