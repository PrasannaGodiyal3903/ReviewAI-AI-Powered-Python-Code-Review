"""Review submission, status polling, detail, retry, and history API routes."""

import hashlib
from pathlib import Path
import tempfile
from uuid import UUID
import zipfile

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.deps import get_current_user_id, get_db
from app.models.finding import Finding
from app.models.review import Review, ReviewFile
from app.schemas.review import (
    FindingListItem,
    ProjectReviewAcceptedResponse,
    QuickReviewRequest,
    QuickReviewResponse,
    RetryReviewResponse,
    ReviewDetailResponse,
    ReviewFileSummary,
    ReviewHistoryResponse,
    ReviewStatusResponse,
    ReviewSummaryItem,
    SeverityCounts,
)
from app.services.review_pipeline import (
    STAGE_LABELS,
    retry_existing_review_pipeline,
    run_quick_review,
    run_zip_review_pipeline,
)

router = APIRouter(prefix="/reviews", tags=["reviews"])

_VALID_SEVERITIES = frozenset({"critical", "high", "medium", "low"})
_VALID_SOURCES = frozenset({"ast", "ai", "ast+ai"})
_UPLOAD_CHUNK_BYTES = 65_536


def review_to_summary_item(review: Review) -> ReviewSummaryItem:
    """Convert a Review ORM row into a summary item for Dashboard & History."""
    total_findings = (
        review.critical_count + review.high_count + review.medium_count + review.low_count
    )
    return ReviewSummaryItem(
        id=review.id,
        project_name=review.project_name,
        review_type=review.review_type,
        python_version=review.python_version,
        archive_filename=review.archive_filename,
        files_total=review.files_total,
        critical_count=review.critical_count,
        high_count=review.high_count,
        medium_count=review.medium_count,
        low_count=review.low_count,
        total_findings=total_findings,
        status=review.status,
        health_score=review.health_score,
        error_message=review.error_message,
        created_at=review.created_at,
    )


def _get_review_or_404(db: Session, review_id: UUID, user_id: UUID | None) -> Review:
    stmt = select(Review).where(Review.id == review_id)
    if user_id is not None:
        stmt = stmt.where(Review.user_id == user_id)
    review = db.scalar(stmt)
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    return review


@router.get("", response_model=ReviewHistoryResponse)
def list_reviews(
    search: str | None = Query(default=None, max_length=200),
    type: str = Query(default="all", pattern="^(all|zip|quick)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    user_id: UUID | None = Depends(get_current_user_id),
) -> ReviewHistoryResponse:
    """Return paginated, searchable, filterable Review History."""
    filters = []
    if user_id is not None:
        filters.append(Review.user_id == user_id)
    if type != "all":
        filters.append(Review.review_type == type)
    if search and search.strip():
        escaped = (
            search.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        pattern = f"%{escaped}%"
        filters.append(
            or_(
                Review.project_name.ilike(pattern, escape="\\"),
                Review.archive_filename.ilike(pattern, escape="\\"),
            )
        )

    count_stmt = select(func.count(Review.id)).where(*filters)
    total = int(db.scalar(count_stmt) or 0)

    items_stmt = (
        select(Review)
        .where(*filters)
        .order_by(Review.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = list(db.scalars(items_stmt))

    return ReviewHistoryResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[review_to_summary_item(r) for r in rows],
    )


@router.post("/quick", response_model=QuickReviewResponse, status_code=status.HTTP_201_CREATED)
def create_quick_review(
    payload: QuickReviewRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: UUID | None = Depends(get_current_user_id),
) -> QuickReviewResponse:
    """Analyze a single Python file synchronously and store results in PostgreSQL."""
    code_bytes = len(payload.code.encode("utf-8", errors="replace"))
    if code_bytes > settings.max_single_file_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=(
                f"File size ({code_bytes} bytes) exceeds maximum single-file limit "
                f"of {settings.max_single_file_bytes} bytes."
            ),
        )

    review = run_quick_review(
        db,
        filename=payload.filename,
        code=payload.code,
        python_version=payload.python_version,
        ruleset=payload.ruleset,
        user_id=user_id,
        settings=settings,
    )

    total_findings = (
        review.critical_count + review.high_count + review.medium_count + review.low_count
    )
    return QuickReviewResponse(
        review_id=review.id,
        status=review.status,
        health_score=review.health_score,
        total_findings=total_findings,
        ai_warning=review.ai_warning,
    )


@router.post(
    "/project",
    response_model=ProjectReviewAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_project_review(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    project_name: str | None = Form(default=None),
    ruleset: str = Form(default="OWASP + PEP8"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: UUID | None = Depends(get_current_user_id),
) -> ProjectReviewAcceptedResponse:
    """Accept a .zip Python project (max 50 MB) and queue background analysis."""
    original_filename = Path(file.filename or "project.zip").name
    if not original_filename.lower().endswith(".zip"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .zip archive files are supported.",
        )

    max_bytes = settings.max_upload_mb * 1024 * 1024
    digest = hashlib.sha256()
    total_bytes = 0
    tmp_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip", prefix="reviewai_upload_") as tmp:
            tmp_path = Path(tmp.name)
            while chunk := await file.read(_UPLOAD_CHUNK_BYTES):
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=f"Archive exceeds the {settings.max_upload_mb} MB upload limit.",
                    )
                digest.update(chunk)
                tmp.write(chunk)
    except HTTPException:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    if total_bytes == 0 or tmp_path is None:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded ZIP archive is empty.",
        )

    if not zipfile.is_zipfile(tmp_path):
        tmp_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a valid ZIP archive.",
        )

    resolved_project_name = (
        project_name.strip()[:255]
        if project_name and project_name.strip()
        else original_filename[:-4][:255] or "python-project"
    )
    sha256_hex = digest.hexdigest()

    review = Review(
        user_id=user_id,
        project_name=resolved_project_name,
        review_type="zip",
        ruleset=ruleset.strip()[:64] or "OWASP + PEP8",
        archive_filename=original_filename[:255],
        archive_size_bytes=total_bytes,
        archive_sha256=sha256_hex,
        status="pending",
        current_stage=1,
        progress_pct=0,
    )
    db.add(review)
    db.commit()
    db.refresh(review)

    background_tasks.add_task(run_zip_review_pipeline, review.id, tmp_path)

    return ProjectReviewAcceptedResponse(
        review_id=review.id,
        project_name=review.project_name,
        archive_filename=review.archive_filename or original_filename,
        archive_size_bytes=total_bytes,
        archive_sha256=sha256_hex,
        status=review.status,
    )


@router.get("/{review_id}/status", response_model=ReviewStatusResponse)
def get_review_status(
    review_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID | None = Depends(get_current_user_id),
) -> ReviewStatusResponse:
    """Return current stage, progress percentage, and counters for a review."""
    review = _get_review_or_404(db, review_id, user_id)
    return ReviewStatusResponse(
        review_id=review.id,
        status=review.status,
        current_stage=review.current_stage,
        stage_label=STAGE_LABELS.get(review.current_stage, "AST Parsing & Structure"),
        progress_pct=review.progress_pct,
        current_file=review.current_file,
        files_processed=review.files_processed,
        files_total=review.files_total,
        total_loc=review.total_loc,
        excluded_count=review.excluded_count,
        python_version=review.python_version,
        error_message=review.error_message,
    )


@router.get("/{review_id}", response_model=ReviewDetailResponse)
def get_review_detail(
    review_id: UUID,
    severity: str | None = Query(default=None),
    file_id: UUID | None = Query(default=None),
    source: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user_id: UUID | None = Depends(get_current_user_id),
) -> ReviewDetailResponse:
    """Return full review results, file tree list, and filterable findings."""
    if severity is not None and severity.lower() not in _VALID_SEVERITIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid severity filter. Allowed: critical, high, medium, low.",
        )
    if source is not None and source.lower() not in _VALID_SOURCES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid source filter. Allowed: ast, ai, ast+ai.",
        )

    review = _get_review_or_404(db, review_id, user_id)

    files = list(
        db.scalars(
            select(ReviewFile)
            .where(ReviewFile.review_id == review.id)
            .order_by(ReviewFile.file_path.asc())
        )
    )
    path_by_file_id = {rf.id: rf.file_path for rf in files}

    finding_filters = [Finding.review_id == review.id]
    if severity is not None:
        finding_filters.append(Finding.severity == severity.lower())
    if file_id is not None:
        finding_filters.append(Finding.file_id == file_id)
    if source is not None:
        finding_filters.append(Finding.source == source.lower())

    finding_rows = list(
        db.scalars(
            select(Finding)
            .where(*finding_filters)
            .order_by(Finding.line_start.asc(), Finding.created_at.asc())
        )
    )

    return ReviewDetailResponse(
        id=review.id,
        project_name=review.project_name,
        review_type=review.review_type,
        ruleset=review.ruleset,
        python_version=review.python_version,
        status=review.status,
        health_score=review.health_score,
        health_score_is_heuristic=True,
        files_total=review.files_total,
        total_loc=review.total_loc,
        excluded_count=review.excluded_count,
        counts=SeverityCounts(
            critical=review.critical_count,
            high=review.high_count,
            medium=review.medium_count,
            low=review.low_count,
        ),
        ai_warning=review.ai_warning,
        error_message=review.error_message,
        created_at=review.created_at,
        completed_at=review.completed_at,
        files=[
            ReviewFileSummary(
                id=rf.id,
                file_path=rf.file_path,
                loc=rf.loc,
                parse_error=rf.parse_error,
                finding_count=rf.finding_count,
            )
            for rf in files
        ],
        findings=[
            FindingListItem(
                id=f.id,
                file_id=f.file_id,
                file_path=path_by_file_id.get(f.file_id, ""),
                rule_id=f.rule_id,
                cwe_id=f.cwe_id,
                source=f.source,
                severity=f.severity,
                category=f.category,
                confidence=f.confidence,
                title=f.title,
                summary=f.summary,
                line_start=f.line_start,
                line_end=f.line_end,
            )
            for f in finding_rows
        ],
    )


@router.post(
    "/{review_id}/retry",
    response_model=RetryReviewResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_review(
    review_id: UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user_id: UUID | None = Depends(get_current_user_id),
) -> RetryReviewResponse:
    """Retry a failed review if its extracted source files are already stored in DB."""
    review = _get_review_or_404(db, review_id, user_id)

    if review.status != "failed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only failed reviews can be retried (current status: {review.status}).",
        )

    stored_files_count = int(
        db.scalar(select(func.count(ReviewFile.id)).where(ReviewFile.review_id == review.id)) or 0
    )
    if stored_files_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No source files were persisted before failure; please re-upload the archive.",
        )

    review.status = "pending"
    review.error_message = None
    review.ai_warning = None
    review.completed_at = None
    review.progress_pct = 10
    db.commit()

    background_tasks.add_task(retry_existing_review_pipeline, review.id)

    return RetryReviewResponse(
        review_id=review.id,
        status="pending",
        message="Review queued for retry.",
    )
