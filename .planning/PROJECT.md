# Project: VestiAI

## Vision
VestiAI is an AI-powered virtual try-on e-commerce platform. Customers upload their photo, select a garment, and VestiAI generates an edited image showing them wearing that garment using free Open VTON neural synthesis (IDM-VTON, OOTDiffusion, FASHN VTON) with optional Gemini/Decart support.

## Product Boundary
- Still-image virtual try-on ONLY
- NO 3D avatars, 3D clothing assets, or live AI video
- Results presented as AI-generated previews, NOT guaranteed product replicas

## Architecture
```
Customer Browser (Next.js on Vercel)
        │
        ▼
   FastAPI Backend (Container Host)
   ┌─────────┬──────────┬──────────┐
   │  Auth   │ Uploads  │ Try-On   │
   │ Service │ Service  │ Service  │
   └────┬────┴────┬─────┴────┬─────┘
        │         │          │
   PostgreSQL  Cloudflare  Redis + Celery
   (Users,     R2 (Images) (Job Queue)
    Products,                │
    Jobs)                    ▼
                       IDM-VTON / OOTDiffusion
                       (Free VTON Inference)
```

## Tech Stack
| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 16 + TypeScript + Tailwind CSS |
| Backend | Python 3.13 + FastAPI + Pydantic v2 |
| Database | SQLite (local dev) / PostgreSQL + SQLAlchemy 2.0 + Alembic |
| AI Model | Free Open VTON (IDM-VTON, OOTDiffusion, FASHN-VTON) + optional Gemini / Decart |
| Image Storage | Local Disk (dev) / Cloudflare R2 (prod signed URLs) |
| Background Jobs | FastAPI BackgroundTasks (dev) / Redis + Celery (prod) |
| Auth | JWT-based (bcrypt password hashing + guest sessions) |
| Deployment | Vercel (frontend) + Railway/Render (backend) |
| Monitoring | Sentry + structured logging |

## Architectural Boundaries
- `apps/web/` — Next.js frontend (TypeScript)
- `apps/api/` — FastAPI backend (Python)
- `apps/api/providers/` — AI provider abstraction (FreeVTON, Gemini, Decart, Mock)
- `apps/api/services/` — Business logic layer
- `apps/api/models/` — SQLAlchemy ORM models
- `apps/api/schemas/` — Pydantic request/response schemas
- `apps/api/storage/` — R2 storage adapter
- `apps/api/workers/` — Celery background tasks
- `packages/shared-types/` — Shared TypeScript types

## Key Constraints
- Decart API key NEVER exposed to browser
- Customer photos treated as sensitive personal content
- All images stored in R2, never in PostgreSQL
- Provider abstraction so AI model is swappable
- Job queue prevents long AI requests from blocking the website
- Prompt templates versioned and managed server-side
