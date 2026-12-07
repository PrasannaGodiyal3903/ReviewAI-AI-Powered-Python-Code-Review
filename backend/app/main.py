"""FastAPI application entrypoint for ReviewAI."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import update

from app.api.router import api_router
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.review import Review

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Recover any in-process BackgroundTasks interrupted by a previous restart.

    FastAPI BackgroundTasks run in memory and are not durable across restarts.
    Marking stale 'pending'/'processing' reviews as 'failed' prevents endless polling.
    """
    try:
        with SessionLocal() as db:
            stmt = (
                update(Review)
                .where(Review.status.in_(["pending", "processing"]))
                .values(
                    status="failed",
                    error_message="Server restarted before analysis finished. Please retry.",
                )
            )
            result = db.execute(stmt)
            db.commit()
            if result.rowcount:
                logger.warning("Marked %s interrupted review(s) as failed on startup.", result.rowcount)
    except Exception as exc:
        # Log clearly without crashing startup so /api/health can still report DB status.
        logger.warning("Startup DB recovery skipped (database unreachable): %s", exc)
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)
    return app


app = create_app()
