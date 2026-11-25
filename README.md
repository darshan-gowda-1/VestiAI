# VestiAI — AI-Powered Virtual Try-On Platform

> Upload your photo. Pick a garment. See yourself wearing it — powered for free by Open VTON (IDM-VTON & OOTDiffusion).

## 🏗️ Architecture

```
┌─────────────────────────────┐
│  Next.js 15 Frontend        │  ← Vercel
│  TypeScript + Tailwind +    │
│  shadcn/ui                  │
└─────────────┬───────────────┘
              │ REST API
┌─────────────▼───────────────┐
│  FastAPI Backend             │  ← Railway / Render
│  Auth · Uploads · Try-On    │
│  Products · Admin            │
└──┬──────────┬───────────┬───┘
   │          │           │
┌──▼──┐  ┌───▼───┐  ┌────▼────┐
│ PG  │  │  R2   │  │ Redis + │
│     │  │       │  │ Celery  │
└─────┘  └───────┘  └────┬────┘
                         │
                   ┌─────▼─────┐
                   │ Open VTON │
                   │ Free AI   │
                   └───────────┘
```

## 📦 Project Structure

```
VestiAI/
├── apps/
│   ├── web/          # Next.js frontend
│   └── api/          # FastAPI backend
│       ├── app/
│       │   ├── api/v1/       # API routes
│       │   ├── core/         # Config, security, deps
│       │   ├── models/       # SQLAlchemy models
│       │   ├── schemas/      # Pydantic schemas
│       │   ├── services/     # Business logic
│       │   ├── providers/    # AI provider abstraction
│       │   ├── storage/      # R2 adapter
│       │   └── workers/      # Celery tasks
│       ├── alembic/          # DB migrations
│       └── tests/
├── packages/shared-types/    # Shared TS types
├── infra/                    # Docker, deployment configs
├── docs/                     # Architecture docs
├── .planning/                # GSD spec-driven state
├── prd.json                  # Ralph task backlog
└── progress.txt              # Ralph persistent memory
```

## 🚀 Getting Started

### Prerequisites
- Node.js 20+
- Python 3.11+
- PostgreSQL 16
- Redis 7

### Quick Start

1. **Clone and configure**
   ```bash
   git clone <repo-url> VestiAI
   cd VestiAI
   cp .env.example .env
   # Fill in your .env values
   ```

2. **Start infrastructure** (with Docker)
   ```bash
   docker compose up -d
   ```

3. **Backend**
   ```bash
   cd apps/api
   python -m venv venv
   source venv/bin/activate  # or venv\Scripts\activate on Windows
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```

4. **Frontend**
   ```bash
   cd apps/web
   npm install
   npm run dev
   ```

5. **Visit** http://localhost:3000

## 📋 Development Methodology
This project follows the **Unified Autonomous Software Engineering Framework**:
- **GSD**: Spec-Driven Development with `.planning/` state
- **Ralph**: Atomic story execution via `prd.json` + `progress.txt`
- **Roo Code**: Persona discipline (Architect → Code → Debug → Reviewer)
- **CodeRabbit**: Pre-merge quality gates

## 📄 License
Private — All rights reserved.
