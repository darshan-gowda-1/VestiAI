# VestiAI System Architecture

## Overview
VestiAI is an AI-powered virtual try-on e-commerce platform. Customers upload a photo of themselves, select a garment, and VestiAI generates an edited image showing them wearing that garment using **Decart Lucy Image 2**.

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
│  │    DecartProvider  │  MockProvider  │  FutureProvider  │    │
│  └───────────────────────────────────────────────────────┘    │
└──┬───────────────┬──────────────────────────┬────────────────┘
   │               │                          │
   ▼               ▼                          ▼
PostgreSQL    Cloudflare R2             Redis + Celery
(Metadata)    (Image Files)             (Job Queue)
                                             │
                                             ▼
                                     Decart Lucy Image 2
                                     (AI Generation API)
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

### AI Provider (Decart Lucy Image 2)
- POST https://api.decart.ai/v1/generate/lucy-image-2
- Multipart: person image + garment reference + prompt
- API key kept server-side only
- Response: generated image bytes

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
8. Worker sends multipart request to Decart API
9. Worker validates response as valid image
10. Worker uploads result to R2
11. Worker updates job record (status: completed, result_url, cost, timing)
12. Frontend polls `GET /api/v1/tryons/{id}` and displays result
