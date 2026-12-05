# VestiAI — Luxury AI Fashion Commerce & Try-On-Anywhere Atelier

Full-stack AI Fashion E-Commerce platform powered by **[`franciszzj/Leffa`](https://github.com/franciszzj/Leffa)** (*Learning Flow Fields in Attention*), **Three.js Interactive 3D Stages**, **Try On Anywhere**, and **Hybrid Image-to-Live-Video Runway Transitions**.

## Highlights

- **Full Ready-to-Wear Storefront**: 13 curated luxury garments across 6 categories (`tshirt`, `shirt`, `jacket`, `dress`, `trousers`, `skirt`) with size (`XS`–`XL`) & colorway variants, `/products/[id]` detail pages, smart size recommender, verified client reviews, wishlist, shopping bag drawer, promo checkout (`ATELIER20`), and order tracking.
- **Try On Anywhere**: Upload your portrait once and launch virtual try-on from any product card, product page, or wishlist modal without leaving the storefront.
- **Hybrid Image-to-Live-Video Transition**:
  - **GPU Runway Video (`/tryons/{id}/animate`)**: Optional SVD-XT FP16 synthesis on the Kaggle/Colab T4 worker (`ENABLE_SVD_VIDEO=true`).
  - **Instant Browser 3D Motion & Morph Transition**: 60FPS WebGL/Canvas photo-to-fit morph, runway walk, 3D orbit, and breeze sway transitions with direct `.webm` export + live camera mirror tracking.
- **Three.js 3D Stages & Obsidian Noir Theme**: Interactive 3D draped silk wave backdrop (`AtelierHero3D`), 360° rotatable garment showcase (`Garment3DShowcase`), and Obsidian Noir & Champagne Gold dark default with Warm Ivory light-mode toggle.
- **AI Explainability & ML Research Lab (`/analytics`)**: Stage-by-stage visual breakdown (`Portrait` → `DensePose` → `Agnostic Mask` → `Leffa Output`), real unmasked background SSIM/PSNR preservation metrics, per-stage latency profiling, and try-on-to-bag conversion funnel.

## Local Development

### 1. Backend (`apps/api`)
```powershell
Push-Location apps\api
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend (`apps/web`)
```powershell
Push-Location apps\web
npm.cmd run dev -- -p 3000 -H 127.0.0.1
```

### 3. Connect External Leffa GPU
1. Run `infra/leffa/kaggle_leffa_cell.py` (or `infra/leffa/VestiAI_Leffa_GPU.ipynb`) in a Kaggle T4 x2 or Google Colab T4 cell.
2. Open `http://127.0.0.1:3000/studio`, click **Connect Leffa GPU**, and paste the printed Tunnel URL and Worker Token.
