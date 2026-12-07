"""Pydantic schemas for review submissions, status polling, details, and history."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class SeverityCounts(BaseModel):
    """Per-severity finding counts."""

    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0


class QuickReviewRequest(BaseModel):
    """Payload for submitting a single Python file review."""

    filename: str = Field(default="snippet.py", min_length=1, max_length=255)
    code: str = Field(min_length=1)
    python_version: str | None = Field(default="Python 3.12", max_length=32)
    ruleset: str = Field(default="OWASP + PEP8", min_length=1, max_length=64)

    @field_validator("filename")
    @classmethod
    def normalize_filename(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Filename cannot contain null bytes.")
        cleaned = value.strip().replace("\\", "/").split("/")[-1]
        if not cleaned or cleaned in {".", ".."}:
            raise ValueError("Filename cannot be empty.")
        return cleaned if cleaned.endswith(".py") else f"{cleaned}.py"

    @field_validator("code")
    @classmethod
    def validate_non_whitespace_code(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Python source code cannot be empty.")
        return value


class QuickReviewResponse(BaseModel):
    """Response returned after completing a quick single-file review."""

    review_id: UUID
    status: str
    health_score: int | None
    total_findings: int
    ai_warning: str | None = None


class ProjectReviewAcceptedResponse(BaseModel):
    """Response returned immediately when a ZIP archive review is queued."""

    review_id: UUID
    project_name: str
    archive_filename: str
    archive_size_bytes: int
    archive_sha256: str
    status: str


class ReviewStatusResponse(BaseModel):
    """Polling payload for ZIP project review progress."""

    review_id: UUID
    status: str
    current_stage: int
    stage_label: str
    progress_pct: int
    current_file: str | None = None
    files_processed: int
    files_total: int
    total_loc: int
    excluded_count: int
    python_version: str | None = None
    error_message: str | None = None


class ReviewFileSummary(BaseModel):
    """Summary of an analyzed Python file within a review."""

    id: UUID
    file_path: str
    loc: int
    parse_error: str | None = None
    finding_count: int


class FindingListItem(BaseModel):
    """Finding summary item displayed in Project Analysis Results."""

    id: UUID
    file_id: UUID
    file_path: str
    rule_id: str
    cwe_id: str | None = None
    source: str
    severity: str
    category: str
    confidence: int
    title: str
    summary: str
    line_start: int
    line_end: int


class ReviewDetailResponse(BaseModel):
    """Full review details, file list, and grouped/filterable findings."""

    id: UUID
    project_name: str
    review_type: str
    ruleset: str
    python_version: str | None = None
    status: str
    health_score: int | None = None
    health_score_is_heuristic: bool = True
    files_total: int
    total_loc: int
    excluded_count: int
    counts: SeverityCounts
    ai_warning: str | None = None
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    files: list[ReviewFileSummary]
    findings: list[FindingListItem]


class RetryReviewResponse(BaseModel):
    """Response returned when a failed review is queued for retry."""

    review_id: UUID
    status: str
    message: str


class ReviewSummaryItem(BaseModel):
    """Row representation used by Dashboard recent reviews and Review History."""

    id: UUID
    project_name: str
    review_type: Literal["quick", "zip"] | str
    python_version: str | None = None
    archive_filename: str | None = None
    files_total: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    total_findings: int
    status: str
    health_score: int | None = None
    error_message: str | None = None
    created_at: datetime


class ReviewHistoryResponse(BaseModel):
    """Paginated Review History response."""

    total: int
    page: int
    page_size: int
    items: list[ReviewSummaryItem]
