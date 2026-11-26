# VestiAI System Architecture

## Overview
VestiAI is an AI-powered virtual try-on e-commerce platform. Customers upload a photo of themselves, select a garment, and VestiAI generates an edited image showing them wearing that garment using zero-cost **Open VTON** models (**IDM-VTON**, **OOTDiffusion**, and optional **Gemini Image Editing**).

## System Design

```
┌──────────────────────────────────────────────────────────────┐
│                     Customer Browser                         │
│               Next.js 15 (TypeScript + Tailwind)             │
└───────────────────────┬──────────────────────────────────────┘
                        │ HTTPS (REST API + Signed Upload URLs)
                        ▼
┌──────────────────────────────────────────────────────────────┐
│                     FastAPI Backend                           │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐    │
│  │   Auth   │ │ Uploads  │ │ Products │ │  Try-On Jobs  │    │
│  │ Service  │ │ Service  │ │ Service  │ │   Service     │    │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └──────┬───────┘    │
│       │             │            │               │            │
│  ┌────▼─────────────▼────────────▼───────────────▼──────┐    │
│  │              Provider Abstraction Layer                │    │
│  │   FreeVTONProvider  │  GeminiProvider  │  MockProvider │    │
│  └───────────────────────────────────────────────────────┘    │
└──┬───────────────┬──────────────────────────┬────────────────┘
   │               │                          │
   ▼               ▼                          ▼
PostgreSQL    Cloudflare R2             Redis + Celery
(Metadata)    (Image Files)             (Job Queue)
                                             │
                                             ▼
                                    IDM-VTON / OOTDiffusion
                                     (Free VTON Inference)
```

## Component Responsibilities

### Frontend (Next.js 15)
- Server-side rendering for SEO and performance
- Image upload with client-side validation
- Try-on studio with drag-and-drop
- Product catalogue browsing
- Real-time job status polling
- Before/after comparison UI
- User dashboard and admin panel

### Backend (FastAPI)
- JWT authentication and role-based access control
- Image upload validation (type, size, signature, dimensions)
- Signed URL generation for R2
- Try-on job creation and management
- Prompt template construction (server-side only)
- AI provider abstraction
- Usage tracking and cost recording
- Admin analytics

### Database (PostgreSQL)
- User accounts and authentication
- Product catalogue and categories
- Try-on job metadata and history
- Usage and cost records
- Consent tracking
- Order management (future)

### Storage (Cloudflare R2)
- Person photos (private, signed URLs)
- Garment reference images
- Product catalogue images
- Generated try-on results
- Temporary uploads

### Background Processing (Redis + Celery)
- Async try-on generation jobs
- Job state machine (queued → processing → completed/failed)
- Retry logic for transient failures
- Timeout handling

### AI Providers (Open VTON Default + External Colab GPU + Optional Gemini / Decart)
- `FreeVTONProvider` (Default, \$0.00): Async Gradio cascade (`BoyuanJiang/FitDiT`, `yisol/IDM-VTON`, `franciszzj/Leffa`, `levihsu/OOTDiffusion`, `fashn-ai/fashn-vton-1.5`)
- `RemoteGPUProvider` (External Colab / Kaggle / Cloud GPU): Delegates heavy inference (**CatVTON-Flux** FLUX.1-Fill via `infra/colab/VestiAI_CatVTON_Flux_GPU_Worker.ipynb` or **FASHN VTON v1.5** via `infra/colab/VestiAI_External_GPU_Worker.ipynb`) via `X-Worker-Token`-authenticated HTTPS tunnel
- `GeminiProvider` (Optional): Multimodal editing via Google AI Studio (`GEMINI_API_KEY`)
- `DecartProvider` (Optional): Multipart POST to `api.decart.ai/v1/generate/lucy-image-2`
- Any optional API keys kept strictly server-side
- Response: normalized JPEG image bytes

## Security Architecture
- API key never exposed to browser
- Private R2 buckets with signed URLs
- JWT tokens with expiration
- bcrypt password hashing
- File signature validation (not just extension)
- Rate limiting per user
- Ownership checks on every resource access
- CORS restricted to frontend origin
- No logging of raw images, keys, or passwords

## Data Flow: Try-On Generation
1. Customer uploads person photo → Signed URL → R2
2. Customer selects garment (catalogue or upload)
3. Frontend sends `POST /api/v1/tryons` with image IDs + category
4. Backend creates job record (status: queued)
5. Celery worker picks up job
6. Worker loads images from R2
7. Worker builds prompt (base + category + product description)
8. Worker dispatches portrait, garment reference, and prompt to the active AI provider (`FreeVTONProvider` by default, or configured `GeminiProvider` / `DecartProvider`)
9. Worker validates response as valid image
10. Worker uploads result to R2
11. Worker updates job record (status: completed, result_url, cost, timing)
12. Frontend polls `GET /api/v1/tryons/{id}` and displays result
