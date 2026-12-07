"""Initial ReviewAI schema: reviews, review_files, findings.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-07 21:35:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "reviews",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_name", sa.String(length=255), nullable=False),
        sa.Column("review_type", sa.String(length=20), nullable=False),
        sa.Column("ruleset", sa.String(length=64), nullable=False),
        sa.Column("python_version", sa.String(length=32), nullable=True),
        sa.Column("archive_filename", sa.String(length=255), nullable=True),
        sa.Column("archive_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("archive_sha256", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("current_stage", sa.Integer(), nullable=False),
        sa.Column("progress_pct", sa.Integer(), nullable=False),
        sa.Column("current_file", sa.String(length=512), nullable=True),
        sa.Column("files_total", sa.Integer(), nullable=False),
        sa.Column("files_processed", sa.Integer(), nullable=False),
        sa.Column("excluded_count", sa.Integer(), nullable=False),
        sa.Column("total_loc", sa.Integer(), nullable=False),
        sa.Column("health_score", sa.Integer(), nullable=True),
        sa.Column("critical_count", sa.Integer(), nullable=False),
        sa.Column("high_count", sa.Integer(), nullable=False),
        sa.Column("medium_count", sa.Integer(), nullable=False),
        sa.Column("low_count", sa.Integer(), nullable=False),
        sa.Column("ai_warning", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reviews_user_id", "reviews", ["user_id"], unique=False)
    op.create_index(
        "ix_reviews_created_at_desc",
        "reviews",
        [sa.literal_column("created_at DESC")],
        unique=False,
    )

    op.create_table(
        "review_files",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("review_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("file_path", sa.String(length=512), nullable=False),
        sa.Column("loc", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("parse_error", sa.Text(), nullable=True),
        sa.Column("finding_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["review_id"], ["reviews.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "review_id", name="uq_review_files_id_review_id"),
        sa.UniqueConstraint("review_id", "file_path", name="uq_review_files_review_id_path"),
    )
    op.create_index("ix_review_files_review_id", "review_files", ["review_id"], unique=False)

    op.create_table(
        "findings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("review_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("file_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rule_id", sa.String(length=32), nullable=False),
        sa.Column("cwe_id", sa.String(length=32), nullable=True),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("line_start", sa.Integer(), nullable=False),
        sa.Column("line_end", sa.Integer(), nullable=False),
        sa.Column("code_snippet", sa.Text(), nullable=False),
        sa.Column("why_it_fails", sa.Text(), nullable=False),
        sa.Column("production_impact", sa.Text(), nullable=False),
        sa.Column("suggested_fix_title", sa.String(length=255), nullable=False),
        sa.Column("suggested_code", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("line_start >= 1", name="ck_findings_line_start_positive"),
        sa.CheckConstraint("line_end >= line_start", name="ck_findings_line_end_gte_start"),
        sa.ForeignKeyConstraint(["review_id"], ["reviews.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["file_id", "review_id"],
            ["review_files.id", "review_files.review_id"],
            ondelete="CASCADE",
            name="fk_findings_file_same_review",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_findings_review_id", "findings", ["review_id"], unique=False)
    op.create_index("ix_findings_file_id", "findings", ["file_id"], unique=False)
    op.create_index(
        "ix_findings_review_severity",
        "findings",
        ["review_id", "severity"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_findings_review_severity", table_name="findings")
    op.drop_index("ix_findings_file_id", table_name="findings")
    op.drop_index("ix_findings_review_id", table_name="findings")
    op.drop_table("findings")

    op.drop_index("ix_review_files_review_id", table_name="review_files")
    op.drop_table("review_files")

    op.drop_index("ix_reviews_created_at_desc", table_name="reviews")
    op.drop_index("ix_reviews_user_id", table_name="reviews")
    op.drop_table("reviews")
