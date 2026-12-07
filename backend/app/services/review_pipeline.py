"""Review processing pipeline connecting AST analysis, ZIP extraction, OpenAI, and scoring.

Design notes:
- Persists Review, ReviewFile, and Finding records cleanly via SQLAlchemy.
- Never executes or imports uploaded Python code.
- Uses FastAPI BackgroundTasks (via router) for ZIP reviews; temporary ZIP files
  are always deleted in a `finally` block.
- Preserves all AST findings if OpenAI is unavailable or returns invalid output.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.db.session import SessionLocal
from app.models.finding import Finding
from app.models.review import Review, ReviewFile
from app.services.ai_reviewer import (
    AIReviewerConfig,
    ReviewedFinding,
    review_file_with_ai,
    sanitize_error_message,
)
from app.services.ast_analyzer import ASTAnalyzerConfig, analyze_python_source
from app.services.scoring import ScoreWeights, calculate_health_score
from app.services.zip_processor import ZipProcessorConfig, ZipSecurityError, process_zip_archive

logger = logging.getLogger(__name__)

STAGE_LABELS = {
    1: "AST Parsing & Structure",
    2: "Security Analysis",
    3: "Fix Synthesis",
}


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def _build_ast_config(settings: Settings) -> ASTAnalyzerConfig:
    return ASTAnalyzerConfig(
        max_file_bytes=settings.max_single_file_bytes,
        max_lines=settings.max_lines_per_file,
        max_ast_depth=settings.max_ast_depth,
        max_ast_nodes=settings.max_ast_nodes,
    )


def _build_zip_config(settings: Settings) -> ZipProcessorConfig:
    return ZipProcessorConfig(
        max_upload_bytes=settings.max_upload_mb * 1024 * 1024,
        max_uncompressed_bytes=settings.max_uncompressed_mb * 1024 * 1024,
        max_py_files=settings.max_zip_files,
        max_single_file_bytes=settings.max_single_file_bytes,
        max_total_source_bytes=settings.max_total_source_bytes,
    )


def _build_ai_config(settings: Settings) -> AIReviewerConfig:
    return AIReviewerConfig(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        model=settings.openai_model,
    )


def _build_score_weights(settings: Settings) -> ScoreWeights:
    return ScoreWeights(
        critical=settings.score_weight_critical,
        high=settings.score_weight_high,
        medium=settings.score_weight_medium,
        low=settings.score_weight_low,
    )


def _create_finding_orm(
    *,
    review_id: UUID,
    file_id: UUID,
    item: ReviewedFinding,
) -> Finding:
    return Finding(
        review_id=review_id,
        file_id=file_id,
        rule_id=item.rule_id,
        cwe_id=item.cwe_id,
        source=item.source,
        severity=item.severity,
        category=item.category,
        confidence=item.confidence,
        title=item.title,
        summary=item.summary,
        line_start=item.line_start,
        line_end=item.line_end,
        code_snippet=item.code_snippet,
        why_it_fails=item.why_it_fails,
        production_impact=item.production_impact,
        suggested_fix_title=item.suggested_fix_title,
        suggested_code=item.suggested_code,
    )


def _count_severities(findings: list[ReviewedFinding]) -> dict[str, int]:
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for f in findings:
        if f.severity in counts:
            counts[f.severity] += 1
    return counts


def _dedupe_warnings(warnings: list[str]) -> str | None:
    seen: list[str] = []
    for w in warnings:
        if w and w not in seen:
            seen.append(w)
    return " | ".join(seen) if seen else None


def run_quick_review(
    db: Session,
    *,
    filename: str,
    code: str,
    python_version: str | None = "Python 3.12",
    ruleset: str = "OWASP + PEP8",
    user_id: UUID | None = None,
    settings: Settings | None = None,
    ai_client: Any | None = None,
) -> Review:
    """Analyze a single Python file synchronously and persist Review, ReviewFile, and Findings."""
    cfg = settings or get_settings()
    ast_cfg = _build_ast_config(cfg)
    ai_cfg = _build_ai_config(cfg)
    weights = _build_score_weights(cfg)

    review = Review(
        user_id=user_id,
        project_name=filename,
        review_type="quick",
        ruleset=ruleset,
        python_version=python_version,
        status="processing",
        current_stage=1,
        progress_pct=20,
        current_file=filename,
        files_total=1,
        files_processed=0,
    )
    db.add(review)
    db.flush()

    ast_res = analyze_python_source(code, file_path=filename, config=ast_cfg)
    review_file = ReviewFile(
        review_id=review.id,
        file_path=filename,
        loc=ast_res.loc,
        content=code,
        parse_error=ast_res.parse_error,
        finding_count=0,
    )
    db.add(review_file)
    db.flush()

    if ast_res.parse_error is not None and not ast_res.findings:
        # SyntaxError or resource limit on the single file -> complete without misleading 100 score.
        review.total_loc = ast_res.loc
        review.files_processed = 1
        review.current_stage = 3
        review.progress_pct = 100
        review.health_score = None
        review.status = "completed"
        review.completed_at = utc_now()
        db.commit()
        db.refresh(review)
        return review

    review.current_stage = 2
    review.progress_pct = 60
    db.flush()

    ai_res = review_file_with_ai(
        file_path=filename,
        source=code,
        ast_findings=ast_res.findings,
        config=ai_cfg,
        ruleset=ruleset,
        allowed_file_paths={filename},
        client=ai_client,
    )

    review.current_stage = 3
    review.progress_pct = 90

    for item in ai_res.findings:
        db.add(_create_finding_orm(review_id=review.id, file_id=review_file.id, item=item))

    counts = _count_severities(ai_res.findings)
    score_res = calculate_health_score(
        critical=counts["critical"],
        high=counts["high"],
        medium=counts["medium"],
        low=counts["low"],
        files_analyzed=1,
        weights=weights,
    )

    review_file.finding_count = len(ai_res.findings)
    review.total_loc = ast_res.loc
    review.files_processed = 1
    review.critical_count = counts["critical"]
    review.high_count = counts["high"]
    review.medium_count = counts["medium"]
    review.low_count = counts["low"]
    review.health_score = score_res.score
    review.ai_warning = ai_res.ai_warning
    review.progress_pct = 100
    review.status = "completed"
    review.completed_at = utc_now()

    db.commit()
    db.refresh(review)
    return review


def _analyze_persisted_files(
    db: Session,
    *,
    review: Review,
    file_records: list[ReviewFile],
    settings: Settings,
    ai_client: Any | None = None,
) -> None:
    """Run AST analysis and prioritized OpenAI review over persisted ReviewFile rows."""
    ast_cfg = _build_ast_config(settings)
    ai_cfg = _build_ai_config(settings)
    weights = _build_score_weights(settings)

    allowed_paths = {rf.file_path for rf in file_records}
    ast_results_by_file: dict[UUID, list] = {}

    total_files = max(1, len(file_records))
    for idx, rf in enumerate(file_records, start=1):
        review.current_file = rf.file_path
        review.files_processed = idx
        review.progress_pct = 15 + int((idx / total_files) * 25)  # 15% -> 40%

        if rf.parse_error is not None:
            ast_results_by_file[rf.id] = []
            continue

        ast_res = analyze_python_source(rf.content, file_path=rf.file_path, config=ast_cfg)
        if ast_res.parse_error is not None:
            rf.parse_error = ast_res.parse_error
        ast_results_by_file[rf.id] = ast_res.findings

    db.commit()

    # Stage 2: Security Analysis (AST security rules + prioritized AI review).
    review.current_stage = 2
    review.progress_pct = 45
    db.commit()

    # Prioritize files that already have AST findings, then largest LOC files up to cap.
    eligible = [rf for rf in file_records if rf.parse_error is None and rf.content.strip()]
    prioritized = sorted(
        eligible,
        key=lambda rf: (len(ast_results_by_file.get(rf.id, [])) > 0, rf.loc),
        reverse=True,
    )
    ai_target_ids = {rf.id for rf in prioritized[: settings.max_ai_files_per_zip]}

    all_findings: list[ReviewedFinding] = []
    warnings: list[str] = []

    for idx, rf in enumerate(file_records, start=1):
        review.current_file = rf.file_path
        review.files_processed = idx
        review.progress_pct = 45 + int((idx / total_files) * 40)  # 45% -> 85%
        db.commit()

        ast_findings = ast_results_by_file.get(rf.id, [])
        if rf.id in ai_target_ids:
            ai_res = review_file_with_ai(
                file_path=rf.file_path,
                source=rf.content,
                ast_findings=ast_findings,
                config=ai_cfg,
                ruleset=review.ruleset,
                allowed_file_paths=allowed_paths,
                client=ai_client,
            )
            file_findings = ai_res.findings
            if ai_res.ai_warning:
                warnings.append(ai_res.ai_warning)
        else:
            file_findings = [
                ReviewedFinding(
                    rule_id=f.rule_id,
                    category=f.category,
                    severity=f.severity,
                    confidence=f.confidence,
                    title=f.title,
                    summary=f.summary,
                    line_start=f.line_start,
                    line_end=f.line_end,
                    code_snippet=f.code_snippet,
                    why_it_fails=f.why_it_fails,
                    production_impact=f.production_impact,
                    suggested_fix_title=f.suggested_fix_title,
                    suggested_code=f.suggested_code,
                    cwe_id=f.cwe_id,
                    source="ast",
                )
                for f in ast_findings
            ]

        rf.finding_count = len(file_findings)
        for item in file_findings:
            db.add(_create_finding_orm(review_id=review.id, file_id=rf.id, item=item))
            all_findings.append(item)

    # Stage 3: Fix Synthesis & Scoring.
    review.current_stage = 3
    review.progress_pct = 92
    db.flush()

    counts = _count_severities(all_findings)
    score_res = calculate_health_score(
        critical=counts["critical"],
        high=counts["high"],
        medium=counts["medium"],
        low=counts["low"],
        files_analyzed=len(file_records),
        weights=weights,
    )

    review.critical_count = counts["critical"]
    review.high_count = counts["high"]
    review.medium_count = counts["medium"]
    review.low_count = counts["low"]
    review.health_score = score_res.score
    review.ai_warning = _dedupe_warnings(warnings)
    review.current_file = None
    review.progress_pct = 100
    review.status = "completed"
    review.completed_at = utc_now()
    db.commit()


def run_zip_review_pipeline(
    review_id: UUID,
    temp_zip_path: Path,
    *,
    session_factory: sessionmaker[Session] | Callable[[], Session] = SessionLocal,
    settings: Settings | None = None,
    ai_client: Any | None = None,
) -> None:
    """Background worker for ZIP project reviews. Always deletes temp_zip_path."""
    cfg = settings or get_settings()
    zip_cfg = _build_zip_config(cfg)

    try:
        with session_factory() as db:
            review = db.get(Review, review_id)
            if review is None:
                return

            try:
                review.status = "processing"
                review.current_stage = 1
                review.progress_pct = 5
                db.commit()

                zip_res = process_zip_archive(temp_zip_path, config=zip_cfg)

                review.files_total = len(zip_res.python_files)
                review.excluded_count = zip_res.excluded_count
                review.total_loc = zip_res.total_loc
                if zip_res.detected_python_version:
                    review.python_version = zip_res.detected_python_version
                review.progress_pct = 15

                file_records: list[ReviewFile] = []
                for extracted in zip_res.python_files:
                    rf = ReviewFile(
                        review_id=review.id,
                        file_path=extracted.file_path,
                        loc=extracted.loc,
                        content=extracted.content,
                        parse_error=extracted.skipped_reason,
                        finding_count=0,
                    )
                    db.add(rf)
                    file_records.append(rf)

                db.flush()
                _analyze_persisted_files(
                    db,
                    review=review,
                    file_records=file_records,
                    settings=cfg,
                    ai_client=ai_client,
                )
            except ZipSecurityError as exc:
                db.rollback()
                failed_review = db.get(Review, review_id)
                if failed_review is not None:
                    failed_review.status = "failed"
                    failed_review.error_message = str(exc)
                    failed_review.current_file = None
                    db.commit()
            except Exception as exc:
                db.rollback()
                safe_err = sanitize_error_message(exc, cfg.openai_api_key)
                logger.exception("ZIP review %s failed: %s", review_id, safe_err)
                failed_review = db.get(Review, review_id)
                if failed_review is not None:
                    failed_review.status = "failed"
                    failed_review.error_message = f"Review processing failed: {safe_err}"
                    failed_review.current_file = None
                    db.commit()
    finally:
        try:
            if temp_zip_path.exists():
                temp_zip_path.unlink()
        except OSError as exc:
            logger.warning("Failed to delete temporary ZIP %s: %s", temp_zip_path, exc)


def retry_existing_review_pipeline(
    review_id: UUID,
    *,
    session_factory: sessionmaker[Session] | Callable[[], Session] = SessionLocal,
    settings: Settings | None = None,
    ai_client: Any | None = None,
) -> None:
    """Re-run AST + AI analysis on an interrupted/failed review whose files are already in DB."""
    cfg = settings or get_settings()
    with session_factory() as db:
        review = db.get(Review, review_id)
        if review is None:
            return
        try:
            # Clear any partial findings from an aborted run before re-analyzing.
            db.query(Finding).filter(Finding.review_id == review.id).delete()
            file_records = list(
                db.scalars(
                    select(ReviewFile)
                    .where(ReviewFile.review_id == review.id)
                    .order_by(ReviewFile.file_path)
                )
            )
            if not file_records:
                review.status = "failed"
                review.error_message = "No extracted files stored for retry; please re-upload the archive."
                db.commit()
                return

            review.status = "processing"
            review.current_stage = 1
            review.progress_pct = 15
            review.error_message = None
            review.ai_warning = None
            review.completed_at = None
            db.commit()

            _analyze_persisted_files(
                db,
                review=review,
                file_records=file_records,
                settings=cfg,
                ai_client=ai_client,
            )
        except Exception as exc:
            db.rollback()
            safe_err = sanitize_error_message(exc, cfg.openai_api_key)
            failed = db.get(Review, review_id)
            if failed is not None:
                failed.status = "failed"
                failed.error_message = f"Retry failed: {safe_err}"
                db.commit()
