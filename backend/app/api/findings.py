"""Finding detail API route."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user_id, get_db
from app.models.finding import Finding
from app.models.review import Review, ReviewFile
from app.schemas.finding import FindingDetailResponse

router = APIRouter(prefix="/findings", tags=["findings"])


@router.get("/{finding_id}", response_model=FindingDetailResponse)
def get_finding_detail(
    finding_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID | None = Depends(get_current_user_id),
) -> FindingDetailResponse:
    """Return full diagnostic details, code snippet, and AI fix for one finding."""
    stmt = (
        select(Finding, ReviewFile.file_path)
        .join(ReviewFile, Finding.file_id == ReviewFile.id)
        .join(Review, Finding.review_id == Review.id)
        .where(Finding.id == finding_id)
    )
    if user_id is not None:
        stmt = stmt.where(Review.user_id == user_id)

    row = db.execute(stmt).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found.")

    finding, file_path = row
    return FindingDetailResponse(
        id=finding.id,
        review_id=finding.review_id,
        file_id=finding.file_id,
        file_path=file_path,
        rule_id=finding.rule_id,
        cwe_id=finding.cwe_id,
        source=finding.source,
        severity=finding.severity,
        category=finding.category,
        confidence=finding.confidence,
        title=finding.title,
        summary=finding.summary,
        line_start=finding.line_start,
        line_end=finding.line_end,
        code_snippet=finding.code_snippet,
        why_it_fails=finding.why_it_fails,
        production_impact=finding.production_impact,
        suggested_fix_title=finding.suggested_fix_title,
        suggested_code=finding.suggested_code,
        created_at=finding.created_at,
    )
