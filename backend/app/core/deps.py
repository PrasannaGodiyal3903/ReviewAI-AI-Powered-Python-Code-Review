"""Shared FastAPI dependencies (database session & auth-ready user stub)."""

from collections.abc import Generator
from uuid import UUID

from sqlalchemy.orm import Session

from app.db.session import SessionLocal


def get_db() -> Generator[Session, None, None]:
    """Provide a transactional SQLAlchemy session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user_id() -> UUID | None:
    """Return the current authenticated user ID.

    MVP is single-user without authentication, so this returns None.
    Keeping this dependency on review routes makes adding JWT/OAuth later
    straightforward without refactoring routers or services.
    """
    return None
