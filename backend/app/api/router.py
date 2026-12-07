"""Top-level API router mounted at /api."""

from fastapi import APIRouter

from app.api.dashboard import router as dashboard_router
from app.api.findings import router as findings_router
from app.api.health import router as health_router
from app.api.reviews import router as reviews_router

api_router = APIRouter(prefix="/api")
api_router.include_router(health_router)
api_router.include_router(dashboard_router)
api_router.include_router(reviews_router)
api_router.include_router(findings_router)
