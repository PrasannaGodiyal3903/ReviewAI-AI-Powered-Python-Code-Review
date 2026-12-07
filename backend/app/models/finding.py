"""Finding SQLAlchemy ORM model."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.review import Review, ReviewFile


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Finding(Base):
    """Represents a static AST, AI, or AST+AI code review finding."""

    __tablename__ = "findings"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    review_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("reviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, index=True)

    rule_id: Mapped[str] = mapped_column(String(32), nullable=False)
    cwe_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # Distinguishes deterministic AST findings from AI-generated findings.
    source: Mapped[str] = mapped_column(String(16), nullable=False)  # 'ast' | 'ai' | 'ast+ai'
    severity: Mapped[str] = mapped_column(String(16), nullable=False)  # 'critical'|'high'|'medium'|'low'
    category: Mapped[str] = mapped_column(String(32), nullable=False)  # 'security'|'bug'|'performance'|'quality'
    confidence: Mapped[int] = mapped_column(Integer, nullable=False, default=90)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)

    line_start: Mapped[int] = mapped_column(Integer, nullable=False)
    line_end: Mapped[int] = mapped_column(Integer, nullable=False)
    code_snippet: Mapped[str] = mapped_column(Text, nullable=False)

    why_it_fails: Mapped[str] = mapped_column(Text, nullable=False)
    production_impact: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_fix_title: Mapped[str] = mapped_column(String(255), nullable=False)
    suggested_code: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    review: Mapped["Review"] = relationship(
        "Review",
        back_populates="findings",
        foreign_keys=[review_id],
        overlaps="file,findings",
    )
    file: Mapped["ReviewFile"] = relationship(
        "ReviewFile",
        back_populates="findings",
        foreign_keys=[file_id, review_id],
        overlaps="review,findings",
    )

    __table_args__ = (
        # Structurally prevents a Finding from pointing to a ReviewFile of a different Review.
        ForeignKeyConstraint(
            ["file_id", "review_id"],
            ["review_files.id", "review_files.review_id"],
            ondelete="CASCADE",
            name="fk_findings_file_same_review",
        ),
        CheckConstraint("line_start >= 1", name="ck_findings_line_start_positive"),
        CheckConstraint("line_end >= line_start", name="ck_findings_line_end_gte_start"),
        Index("ix_findings_review_severity", "review_id", "severity"),
    )
