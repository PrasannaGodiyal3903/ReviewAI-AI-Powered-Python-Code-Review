"""Pydantic schema for Dashboard summary metrics."""

from pydantic import BaseModel

from app.schemas.review import ReviewSummaryItem, SeverityCounts


class DashboardSummaryResponse(BaseModel):
    """Aggregated workspace metrics and recent reviews for Dashboard."""

    total_reviews: int
    total_files_analyzed: int
    total_loc_scanned: int
    total_issues_detected: int
    severity_distribution: SeverityCounts
    recent_reviews: list[ReviewSummaryItem]
