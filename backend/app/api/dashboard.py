"""Dashboard summary aggregation API route."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.reviews import review_to_summary_item
from app.core.deps import get_current_user_id, get_db
from app.models.review import Review
from app.schemas.dashboard import DashboardSummaryResponse
from app.schemas.review import SeverityCounts

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    user_id: UUID | None = Depends(get_current_user_id),
) -> DashboardSummaryResponse:
    """Return aggregated KPIs, severity distribution, and the 5 most recent reviews."""
    filters = []
    if user_id is not None:
        filters.append(Review.user_id == user_id)

    agg_stmt = select(
        func.count(Review.id),
        func.coalesce(func.sum(Review.files_total), 0),
        func.coalesce(func.sum(Review.total_loc), 0),
        func.coalesce(func.sum(Review.critical_count), 0),
        func.coalesce(func.sum(Review.high_count), 0),
        func.coalesce(func.sum(Review.medium_count), 0),
        func.coalesce(func.sum(Review.low_count), 0),
    ).where(*filters)

    total_reviews, total_files, total_loc, crit, high, med, low = db.execute(agg_stmt).one()
    total_issues = int(crit) + int(high) + int(med) + int(low)

    recent_stmt = (
        select(Review)
        .where(*filters)
        .order_by(Review.created_at.desc())
        .limit(5)
    )
    recent_rows = list(db.scalars(recent_stmt))

    return DashboardSummaryResponse(
        total_reviews=int(total_reviews or 0),
        total_files_analyzed=int(total_files or 0),
        total_loc_scanned=int(total_loc or 0),
        total_issues_detected=total_issues,
        severity_distribution=SeverityCounts(
            critical=int(crit or 0),
            high=int(high or 0),
            medium=int(med or 0),
            low=int(low or 0),
        ),
        recent_reviews=[review_to_summary_item(r) for r in recent_rows],
    )
