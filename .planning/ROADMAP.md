# VestiAI Roadmap

## Phase 1: Project Foundation (Completed)
- [x] 1.1 Initialize monorepo with Git
- [x] 1.2 Set up Next.js 16 + TypeScript + Tailwind + shadcn/ui styling
- [x] 1.3 Set up FastAPI + Python structure
- [x] 1.4 Configure Docker Compose for PostgreSQL + Redis
- [x] 1.5 Add .env.example, .gitignore, README
- [x] 1.6 Add health-check endpoints on both apps
- **Gate**: Frontend and backend foundations built and verified.

## Phase 2: Design System & Frontend Pages (Completed)
- [x] 2.1 VestiAI brand system (colors, typography, spacing)
- [x] 2.2 Home page with hero, how-it-works, featured garments
- [x] 2.3 Navigation and responsive layouts
- [x] 2.4 Try-on studio page (upload zones, category selector, resolution toggle)
- [x] 2.5 Catalogue page with product cards
- [x] 2.6 Results comparison interface (side-by-side, try-on, original)
- [x] 2.7 Legal & privacy pages (/privacy, /terms, /how-it-works)
- **Gate**: All screens navigable and production build passes cleanly.

## Phase 3: Authentication & Database (In Progress / Scaffolded)
- [x] 3.1 Database models for Users, Images, Products, Jobs, Results, Consents
- [x] 3.2 Password hashing (bcrypt) & JWT token utilities
- [x] 3.3 Auth endpoints (/api/v1/auth/register, /api/v1/auth/login)
- [ ] 3.4 Execute Alembic migration on live PostgreSQL instance
- [ ] 3.5 End-to-end user registration and session testing

## Phase 4: Image Upload & R2 Storage (Scaffolded)
- [x] 4.1 R2 storage adapter with signed URLs & byte transfers
- [x] 4.2 Image validation (format, size, dimensions via Pillow)
- [x] 4.3 Upload endpoints (/api/v1/uploads/person, /api/v1/uploads/garment)
- [ ] 4.4 Live R2 bucket verification with credentials

## Phase 5: Lucy Image 2 Integration (Implemented)
- [x] 5.1 VirtualTryOnProvider abstraction
- [x] 5.2 DecartProvider (multipart POST to api.decart.ai/v1/generate/lucy-image-2)
- [x] 5.3 MockProvider for dev/testing
- [x] 5.4 Category-specific prompt templates with identity preservation
- [x] 5.5 Unit tests for prompt service and provider interfaces

## Phase 6: Background Processing (Scaffolded)
- [x] 6.1 Celery app configuration with Redis broker
- [x] 6.2 Try-on worker task with status state machine
- [x] 6.3 Frontend polling helper with timeout handling

## Phase 7: Catalogue & Customer Dashboard (Next)
- [x] 7.1 Catalogue browsing page & category filters
- [ ] 7.2 Customer try-on history dashboard
- [ ] 7.3 Admin product creation and management

## Phase 8: Testing & Quality Evaluation (Next)
- [x] 8.1 Backend unit tests (health, prompts, providers)
- [x] 8.2 Frontend build verification
- [ ] 8.3 Real Decart provider evaluation with benchmark dataset
