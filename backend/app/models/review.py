"""Review and ReviewFile SQLAlchemy ORM models."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.finding import Finding


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Review(Base):
    """Represents a single-file ('quick') or archive ('zip') code review run."""

    __tablename__ = "reviews"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    # Nullable for single-user MVP; allows scoping reviews per user when auth is added.
    user_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True, index=True)

    project_name: Mapped[str] = mapped_column(String(255), nullable=False)
    review_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 'quick' | 'zip'
    ruleset: Mapped[str] = mapped_column(String(64), nullable=False, default="OWASP + PEP8")
    python_version: Mapped[str | None] = mapped_column(String(32), nullable=True)

    archive_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    archive_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    archive_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Status lifecycle: 'pending' -> 'processing' -> 'completed' | 'failed'
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    # Stage: 1 = AST Parsing & Structure, 2 = Security Analysis, 3 = Fix Synthesis
    current_stage: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_file: Mapped[str | None] = mapped_column(String(512), nullable=True)

    files_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    files_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    excluded_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_loc: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # ReviewAI-specific heuristic score (0-100), not an industry standard like CVSS.
    health_score: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Denormalized severity counters keep Dashboard & History queries fast.
    critical_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    high_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    medium_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    low_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    ai_warning: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    files: Mapped[list["ReviewFile"]] = relationship(
        "ReviewFile",
        back_populates="review",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    findings: Mapped[list["Finding"]] = relationship(
        "Finding",
        back_populates="review",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="[Finding.review_id]",
        overlaps="file,findings",
    )

    __table_args__ = (
        Index("ix_reviews_created_at_desc", created_at.desc()),
    )


class ReviewFile(Base):
    """Represents a single Python file analyzed as part of a Review."""

    __tablename__ = "review_files"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    review_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("reviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    loc: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    parse_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    finding_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    review: Mapped["Review"] = relationship("Review", back_populates="files")
    findings: Mapped[list["Finding"]] = relationship(
        "Finding",
        back_populates="file",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="[Finding.file_id, Finding.review_id]",
        overlaps="review,findings",
    )

    __table_args__ = (
        # Composite unique key allows Finding's composite FK to prevent cross-review file references.
        UniqueConstraint("id", "review_id", name="uq_review_files_id_review_id"),
        UniqueConstraint("review_id", "file_path", name="uq_review_files_review_id_path"),
    )
