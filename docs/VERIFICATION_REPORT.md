# VestiAI Verification Report & Known Limitations

**Date**: 2026-12-05  
**Scope**: Full Advancement Plan implementation pass across backend API (`apps/api`), web storefront & studio (`apps/web`), clean-database initialization, automated test suite, and live HTTP server verification.

---

## 1. Automated Verification Results (Current Checkout)

| Check | Command | Outcome | Exact Output Summary |
| :--- | :--- | :--- | :--- |
| **Python Type Check** | `pyrefly check apps/api infra/leffa/leffa_worker_server.py infra/leffa/kaggle_leffa_cell.py` | **PASSED** (`0` errors) | `0 errors (1 suppressed, 28 warnings not shown)` |
| **Backend Automated Tests** | `apps\api\venv\Scripts\pytest.exe apps/api/tests -v` | **PASSED** (`19/19`) | `19 passed in 7.75s` (mocked try-on provider via `ALLOW_MOCK_PROVIDER=true` inside pytest, covers try-on + mask upload, guest merge, size charts, tax calculation, stock deduction/restock cancellation, video fallback status, job cancellation, and analytics scope metadata) |
| **Clean Database Seed Test** | `init_db()` on brand-new temporary `sqlite+aiosqlite` file | **PASSED** | `CLEAN_DB_SEED_TOTAL=13`, `MEN=7`, `WOMEN=6`, category garment size charts generated for all seeded products |
| **Next.js Route Typegen** | `npx.cmd next typegen` | **PASSED** (`0` errors) | `Types generated successfully` |
| **TypeScript Strict Check** | `.\node_modules\.bin\tsc.cmd --noEmit` | **PASSED** (`0` errors) | Exited with code `0` |
| **ESLint Check** | `npm.cmd run lint` | **PASSED** (`0` errors) | `0 errors, 33 warnings` (`@next/next/no-img-element` warnings only) |
| **Next.js Production Build** | `npm.cmd run build` | **PASSED** (`18/18` routes) | Next.js `16.4.6` (Turbopack), compiled in `658ms`, TypeScript in `2.5s`, `18/18` static/partial pages generated |

---

## 2. Implemented Advancement Plan Safeguards

- **Honest Capability & Prototype Transparency**:
  - **Commerce (`checkout`, `orders`, API)**: Orders are persisted with `status="simulated_confirmed"`, atomic stock reservation/deduction, server-computed `8.5%` tax (`tax_usd`), and transactional cancellation/restock (`POST /api/v1/orders/{order_id}/cancel`). Checkout and Order pages clearly state **Simulated Purchase · No Real Payment Processed**.
  - **Video Modes (`ImageToVideoPlayer`, `/api/v1/tryons/{id}/animate`)**: Persists `video_status` (`completed` vs `browser_fallback`) and displays an explicit banner distinguishing **AI Generated Video (SVD-XT)** (requires remote GPU worker with SVD-XT enabled) from **Browser Motion Preview** (client-side 2.5D canvas motion + `.webm` recording).
  - **Sizing & Fit**: Product detail pages separate **Garment Measurements** (`build_size_chart(category_slug, fit_type, sizes)` in cm) and verified fit feedback from the height/weight helper explicitly labeled **Prototype Size Suggestion (Heuristic — Verify Chart)**.
  - **Analytics Scope (`/analytics`, `/api/v1/analytics/overview`)**: Reports real database telemetry (`success_rate_pct`, `avg_queue_ms`, `resolution_distribution`, `provider_breakdown`) alongside `evaluation_scope_note` disclosing small-sample / local SQLite / test-telemetry boundaries.
- **Operational Reliability**:
  - Added pre-flight GPU ping (`GET /api/v1/system/remote-gpu/health`) across Studio and Try On Anywhere modal.
  - Added in-flight try-on cancellation (`POST /api/v1/tryons/{job_id}/cancel`) in UI and API.
  - Added atomic cart/order stock validation (HTTP `409` on insufficient stock), guest-to-user cart & wishlist merge (`POST /api/v1/commerce/merge-guest`, invoked on login), and server-side product pagination (`limit`, `offset`, `X-Total-Count`).

---

## 3. Known Prototype Limitations

1. **External GPU Dependency for Live AI Inference**: `ALLOW_MOCK_PROVIDER` defaults to `false`; real Leffa virtual try-on (`viton_hd` / `dress_code`) and optional SVD-XT video synthesis require connecting an active Kaggle/Colab T4/L4/A100 GPU worker tunnel (`/api/v1/system/remote-gpu`). Without a connected GPU worker, AI try-on generation fails fast with an actionable error instead of faking results, while image-to-motion falls back to client-side **Browser Motion Preview**.
2. **Simulated E-Commerce Fulfillment**: No external payment gateway (e.g., Stripe), real tax nexus engine, shipping carrier webhook, or automated refund workflow is connected.
3. **Heuristic Size Calculator**: The height/weight size recommender remains an empirical prototype heuristic; shoppers should verify the category/silhouette garment measurement chart until brand-specific garment grading tables and fit-calibration studies are added.
4. **Local Development Defaults**: Local verification runs against SQLite (`aiosqlite`) and local filesystem storage (`/api/v1/storage/...`); PostgreSQL, Redis/Celery workers, and Cloudflare R2 object storage remain configured via environment variables for production deployment.
