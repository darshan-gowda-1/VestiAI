"""
VestiAI API v1 Router
Aggregates all v1 endpoint routers.
"""
from fastapi import APIRouter

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.products import router as products_router
from app.api.v1.endpoints.tryons import router as tryons_router
from app.api.v1.endpoints.uploads import router as uploads_router
from app.api.v1.endpoints.system import router as system_router
from app.api.v1.endpoints.commerce import router as commerce_router
from app.api.v1.endpoints.analytics import router as analytics_router

api_v1_router = APIRouter()

api_v1_router.include_router(auth_router)
api_v1_router.include_router(products_router)
api_v1_router.include_router(tryons_router)
api_v1_router.include_router(uploads_router)
api_v1_router.include_router(system_router)
api_v1_router.include_router(commerce_router)
api_v1_router.include_router(analytics_router)


@api_v1_router.get("/health", tags=["health"])
async def api_v1_health():
    """API v1 health check."""
    return {"status": "ok", "api_version": "v1"}
