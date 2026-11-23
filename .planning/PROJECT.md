# Project: VestiAI

## Vision
VestiAI is an AI-powered virtual try-on e-commerce platform. Customers upload their photo, select a garment, and VestiAI generates an edited image showing them wearing that garment using Decart Lucy Image 2.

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
                       Decart Lucy Image 2
                       (AI Generation)
```

## Tech Stack
| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15 + TypeScript + Tailwind CSS + shadcn/ui |
| Backend | Python 3.11+ + FastAPI + Pydantic v2 |
| Database | PostgreSQL + SQLAlchemy 2.0 + Alembic |
| AI Model | Decart Lucy Image 2 (POST api.decart.ai/v1/generate/lucy-image-2) |
| Image Storage | Cloudflare R2 (private buckets, signed URLs) |
| Background Jobs | Redis + Celery |
| Auth | JWT-based (bcrypt password hashing) |
| Deployment | Vercel (frontend) + Railway/Render (backend) |
| Monitoring | Sentry + structured logging |

## Architectural Boundaries
- `apps/web/` — Next.js frontend (TypeScript)
- `apps/api/` — FastAPI backend (Python)
- `apps/api/providers/` — AI provider abstraction (Decart, Mock)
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
