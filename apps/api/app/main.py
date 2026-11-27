"""
VestiAI Backend - FastAPI Application Entry Point
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import init_db
from app.api.v1.router import api_v1_router
from app.providers.factory import get_active_provider_metadata
from app.storage.r2 import storage


logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("vestiai")


if settings.SENTRY_DSN and settings.is_production:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration

    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        integrations=[FastApiIntegration()],
        traces_sample_rate=0.1,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("VestiAI API starting up (env=%s)", settings.APP_ENV)
    await init_db()
    yield
    logger.info("VestiAI API shutting down")


app = FastAPI(
    title="VestiAI API",
    description="AI-Powered Virtual Try-On Platform",
    version="0.2.0",
    lifespan=lifespan,
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
)

cors_origins = list(dict.fromkeys([settings.FRONTEND_URL, "http://localhost:3000", "http://127.0.0.1:3000"]))
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_v1_router, prefix="/api/v1")


@app.get("/health", tags=["health"])
async def health_check():
    """System health and configuration status."""
    provider_name, model_name, is_free_tier = get_active_provider_metadata()
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": "0.2.0",
        "environment": settings.APP_ENV,
        "provider": provider_name,
        "model": model_name,
        "is_free_tier": is_free_tier,
        "decart_configured": settings.decart_configured,
        "storage_mode": "r2" if storage.is_r2_configured else "local",
        "database_mode": "sqlite" if settings.is_sqlite else "postgresql",
    }
