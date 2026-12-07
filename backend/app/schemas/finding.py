"""Pydantic schema for individual finding details."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class FindingDetailResponse(BaseModel):
    """Full finding detail including source snippet, AI explanation, and suggested fix."""

    id: UUID
    review_id: UUID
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
    code_snippet: str
    why_it_fails: str
    production_impact: str
    suggested_fix_title: str
    suggested_code: str | None = None
    created_at: datetime
