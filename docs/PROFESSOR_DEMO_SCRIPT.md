# VestiAI — Professor Presentation & Live Walkthrough Guide

## 1. Problem Statement & Solution Overview
Online fashion returns exceed 25–30% largely due to uncertainty over silhouette, drape, and proportion. **VestiAI** solves this by uniting a full-stack luxury ready-to-wear e-commerce storefront (**Obsidian Atelier**) with remote GPU **Leffa virtual try-on**, **Three.js 3D garment inspection**, **Hybrid Image-to-Live-Video transitions**, and **AI Pipeline Explainability**.

---

## 2. System Architecture Highlights
- **Frontend (`apps/web`)**: Next.js 16 + React 19 + TypeScript + Tailwind CSS v4 + Three.js (`AtelierHero3D` & `Garment3DShowcase`).
- **Backend (`apps/api`)**: Async FastAPI + SQLAlchemy 2.0 + Pydantic v2 + Pillow metric evaluator (`background_ssim` / `background_psnr`).
- **AI Compute (`infra/leffa/`)**: External Kaggle T4 / Google Colab GPU worker running `franciszzj/Leffa` (`VITON-HD` for upper body + `DressCode` for dresses/trousers/skirts) + DensePose IUV + HumanParsing (SCHP) + OpenPose, plus optional `SVD-XT` `/animate` runway video synthesis.

---

## 3. Recommended Live Demo Flow (5–7 Minutes)

1. **Storefront & Obsidian Atelier Design (`/`)**:
   - Point out the Warm Ivory (`#F5F1E8`) / Deep Charcoal (`#151515`) / Muted Champagne (`#C6A875`) design system and interactive Three.js 3D hero silk wave.
   - Show the **3D Orbital Stage** (drag-to-rotate) and strict **Men's Wear vs Women's Wear** separation (`/products?gender=men` & `/products?gender=women`).

2. **Try On Anywhere & Garment Fit (`/products/[id]`)**:
   - Open a garment detail page, show the **Garment Measurement Size Chart** (chest/shoulder/waist/length cm) alongside the labeled **Prototype Size Suggestion**, and launch **Try On Anywhere**.
   - Explain consent logging, EXIF stripping, and pre-flight GPU availability verification.

3. **AI Pipeline Explainability (`X-Ray` in `/studio` + `/analytics`)**:
   - Show side-by-side **Original Portrait** vs **AI-Generated Result (franciszzj/Leffa)**.
   - Switch to **X-Ray** view to explain all 4 pipeline stages:
     1. Input Portrait
     2. DensePose Surface IUV Map
     3. SCHP + OpenPose Agnostic Mask
     4. Leffa Flow-Field Diffusion Synthesis
   - Open `/analytics` to showcase queue/stage latency breakdown, `VITON-HD` vs `DressCode` routing split, and SSIM/PSNR preservation scope.

4. **Hybrid Image-to-Live-Video Transition (`/live` or Modal `Video` tab)**:
   - Highlight the honest distinction in the UI:
     - **Browser Motion Preview**: Instant 60FPS WebGL/Canvas morph & 2.5D depth transition with `.webm` export.
     - **AI Generated Video (SVD-XT)**: Optional remote GPU synthesis when `ENABLE_SVD_VIDEO=true`.
   - Demonstrate the upgraded **Live Camera Mirror** (`/live`) with torso pose guide and **Upload Snapshot** fallback.

5. **Resilient Commerce Flow (`/checkout` & `/orders`)**:
   - Add the fitted garment to Bag, apply promo code `ATELIER20`, complete the clearly labeled **Simulated Purchase** (with 8.5% tax and atomic stock deduction), and show order cancellation & stock restoration on `/orders`.
