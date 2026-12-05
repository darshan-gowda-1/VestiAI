# Project: VestiAI — AI Fashion Atelier & Try-On-Anywhere Commerce

## Vision
VestiAI is a luxury fashion e-commerce platform powered by **Leffa (`franciszzj/Leffa` — Learning Flow Fields in Attention)** with **Hybrid Image-to-Live-Video Transitions**, **Interactive Three.js 3D Showcases**, **AI Pipeline Explainability**, and an **ML Telemetry & Evaluation Lab**.

## Product Scope
- **Full E-Commerce Storefront**: Curated garment catalogue with sizes (`XS`–`XL`), colorways, fabric specs, `/products/[id]` detail pages, Shopping Bag drawer, Wishlist, Promo Codes (`ATELIER20`), Simulated Checkout, Order History, and Customer Reviews.
- **Try On Anywhere**: Global quick-fit modal launchable from any product card, product page, wishlist, or cart item, reusing the customer's uploaded portrait seamlessly.
- **Hybrid Image-to-Live-Video Transition**:
  1. **GPU Runway I2V (`/animate`)**: Optional SVD-XT FP16 video synthesis on the external Kaggle/Colab T4 worker generating downloadable MP4 fashion clips from any Leffa try-on result.
  2. **Instant Browser 3D Motion & Morph Transition**: Real-time WebGL/Canvas depth-parallax, photo-to-fit morph sweep, and live camera mirror tracking with `.webm` export.
- **AI Explainability & Research Lab (`/analytics`)**: Visual stage-by-stage breakdown (`Portrait` → `DensePose` → `Agnostic Mask` → `Leffa Flow-Field Synthesis` → `Live Motion Video`) plus real PSNR / background-preservation SSIM, latency telemetry, and e-commerce conversion metrics.

## Tech Stack
| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 16 + React 19 + TypeScript + Tailwind CSS v4 + Three.js WebGL |
| Theme | Obsidian Noir (`#09090B`) & Champagne Gold (`#D4AF75`) default + Warm Atelier Ivory (`#FAF8F5`) light-mode toggle |
| Backend | Python 3.13 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 Async (SQLite / PostgreSQL) |
| AI Try-On & Video | `franciszzj/Leffa` (`viton_hd` + `dress_code` + DensePose + HumanParsing + OpenPose) & optional SVD-XT FP16 I2V on Kaggle/Colab GPU |
| Image Storage | Local Disk (dev) / Cloudflare R2 (prod) |
| Auth | JWT-based (bcrypt password hashing + guest sessions) |
