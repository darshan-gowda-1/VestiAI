# VestiAI Architecture

VestiAI is a monorepo composed of a Next.js 16 frontend (`apps/web`), a FastAPI + SQLAlchemy 2.0 backend (`apps/api`), and an external GPU worker (`infra/leffa`) running `franciszzj/Leffa`.

## End-to-End Flow

1. **Client Upload**: User uploads a person portrait (`POST /api/v1/uploads/person`), a garment reference (`POST /api/v1/uploads/garment`, or selects a catalogue product), and optionally a binary mask PNG (`POST /api/v1/uploads/mask`).
2. **Job Dispatch**: `POST /api/v1/tryons` creates a `TryOnJob` (`provider="leffa_remote"`, `model_name="franciszzj-leffa"`) and queues `process_tryon_async`.
3. **Remote GPU Execution (`RemoteGPUProvider`)**:
   - Probes `GET /health` expecting `service: "vestiai-leffa-worker"`.
   - Submits multipart images + Leffa parameters (`leffa_model_type`, `ref_acceleration`, `repaint`, `preprocess_garment`, `steps`, `scale`, `seed`) to `POST /tryon/async` and polls `GET /tryon/status/{job_id}`.
4. **Leffa Worker (`infra/leffa/`)**:
   - Auto-selects `viton_hd` (`virtual_tryon.pth`) for upper-body garments or `dress_code` (`virtual_tryon_dc.pth`) for dresses/lower-body garments.
   - Generates DensePose + HumanParsing + OpenPose agnostic masks (or aligns the uploaded custom mask) and restores the original portrait aspect ratio before JPEG encoding (`4:4:4`, quality 95).
