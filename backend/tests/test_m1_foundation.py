"""Milestone 1 foundation tests: ORM schema constraints and /api/health."""

import asyncio
from unittest.mock import MagicMock

import httpx

from app.main import app
from app.models import Finding, Review, ReviewFile


def test_models_define_expected_tables_and_constraints() -> None:
    """Verify Review, ReviewFile, Finding tables and composite integrity constraints."""
    assert Review.__tablename__ == "reviews"
    assert ReviewFile.__tablename__ == "review_files"
    assert Finding.__tablename__ == "findings"

    rf_constraints = {c.name for c in ReviewFile.__table__.constraints if c.name}
    assert "uq_review_files_id_review_id" in rf_constraints
    assert "uq_review_files_review_id_path" in rf_constraints

    f_constraints = {c.name for c in Finding.__table__.constraints if c.name}
    assert "fk_findings_file_same_review" in f_constraints
    assert "ck_findings_line_start_positive" in f_constraints
    assert "ck_findings_line_end_gte_start" in f_constraints


def test_health_endpoint_reports_connected_when_db_succeeds(monkeypatch) -> None:
    """GET /api/health returns 200 when SELECT 1 succeeds."""
    mock_session = MagicMock()
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_session
    mock_cm.__exit__.return_value = False

    monkeypatch.setattr("app.api.health.SessionLocal", lambda: mock_cm)

    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get("/api/health")

    response = asyncio.run(_call())
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}
    mock_session.execute.assert_called_once()


def test_health_endpoint_reports_503_when_db_fails(monkeypatch) -> None:
    """GET /api/health returns 503 with clear status if PostgreSQL is unreachable."""
    def fail_session():
        raise ConnectionError("could not connect to PostgreSQL")

    monkeypatch.setattr("app.api.health.SessionLocal", fail_session)

    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get("/api/health")

    response = asyncio.run(_call())
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "error"
    assert body["database"] == "disconnected"
    assert "could not connect" in body["detail"]
