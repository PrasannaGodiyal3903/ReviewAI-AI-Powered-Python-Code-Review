"""Integration & unit tests for Milestone 3B: Review Processing Pipeline."""

import asyncio
from pathlib import Path
from types import SimpleNamespace
import zipfile

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.db.session import SessionLocal
from app.main import app, lifespan
from app.models import Finding, Review, ReviewFile
from app.services.ai_reviewer import AIFileReviewPayload, _AIEnrichmentItem
from app.services.review_pipeline import (
    retry_existing_review_pipeline,
    run_quick_review,
    run_zip_review_pipeline,
)


class _FakeOpenAIClient:
    def __init__(self, parsed: AIFileReviewPayload) -> None:
        self._parsed = parsed
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(
                parse=lambda **_kw: SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(parsed=self._parsed))]
                )
            )
        )


def test_quick_review_persists_review_file_and_findings_in_postgres() -> None:
    created_ids = []
    code = (
        "from sqlalchemy import text\n"
        "def lookup(db, uid: str):\n"
        "    sql = f\"SELECT * FROM users WHERE id = '{uid}'\"\n"
        "    return db.execute(text(sql))\n"
    )
    try:
        with SessionLocal() as db:
            review = run_quick_review(
                db,
                filename="lookup.py",
                code=code,
                settings=Settings(openai_api_key=""),
            )
            created_ids.append(review.id)

            assert review.status == "completed"
            assert review.review_type == "quick"
            assert review.files_total == 1
            assert review.critical_count == 1
            assert review.health_score == 85
            assert review.ai_warning is not None

            files = list(db.scalars(select(ReviewFile).where(ReviewFile.review_id == review.id)))
            findings = list(db.scalars(select(Finding).where(Finding.review_id == review.id)))
            assert len(files) == 1
            assert files[0].finding_count == 1
            assert len(findings) == 1
            assert findings[0].rule_id == "SEC-001"
            assert findings[0].source == "ast"
    finally:
        with SessionLocal() as db:
            for rid in created_ids:
                obj = db.get(Review, rid)
                if obj is not None:
                    db.delete(obj)
            db.commit()


def test_zip_pipeline_persists_files_findings_and_deletes_temp_zip(tmp_path: Path) -> None:
    zip_path = tmp_path / "sample_repo.zip"
    with zipfile.ZipFile(zip_path, mode="w") as zf:
        zf.writestr("pyproject.toml", '[project]\nrequires-python = ">=3.12"\n')
        zf.writestr(
            "src/app.py",
            "def add_item(x, items=[]):\n    items.append(x)\n    return items\n",
        )
        zf.writestr(".venv/ignored.py", "eval('1')\n")

    created_ids = []
    fake_ai = _FakeOpenAIClient(
        AIFileReviewPayload(
            ast_enrichments=[
                _AIEnrichmentItem(
                    ast_index=0,
                    why_it_fails="Mutable default list is shared across function calls.",
                    production_impact="State leaks across requests.",
                    suggested_fix_title="Default to None",
                    suggested_code="def add_item(x, items=None):\n    if items is None:\n        items = []\n    items.append(x)\n    return items",
                )
            ],
            ai_findings=[],
        )
    )

    try:
        with SessionLocal() as db:
            review = Review(
                project_name="sample_repo",
                review_type="zip",
                archive_filename="sample_repo.zip",
                status="pending",
            )
            db.add(review)
            db.commit()
            created_ids.append(review.id)

        run_zip_review_pipeline(
            created_ids[0],
            zip_path,
            settings=Settings(openai_api_key="sk-test"),
            ai_client=fake_ai,
        )

        # Temp ZIP must always be cleaned up.
        assert not zip_path.exists()

        with SessionLocal() as db:
            done = db.get(Review, created_ids[0])
            assert done is not None
            assert done.status == "completed"
            assert done.current_stage == 3
            assert done.progress_pct == 100
            assert done.files_total == 1
            assert done.excluded_count == 1
            assert done.high_count == 1
            assert done.python_version == "Python (>=3.12)"

            findings = list(db.scalars(select(Finding).where(Finding.review_id == done.id)))
            assert len(findings) == 1
            assert findings[0].source == "ast+ai"
    finally:
        with SessionLocal() as db:
            for rid in created_ids:
                obj = db.get(Review, rid)
                if obj is not None:
                    db.delete(obj)
            db.commit()


def test_zip_pipeline_marks_failed_and_cleans_up_on_malicious_zip(tmp_path: Path) -> None:
    bad_zip = tmp_path / "malicious.zip"
    with zipfile.ZipFile(bad_zip, mode="w") as zf:
        zf.writestr("../../escape.py", "print('bad')\n")

    created_ids = []
    try:
        with SessionLocal() as db:
            review = Review(
                project_name="malicious",
                review_type="zip",
                archive_filename="malicious.zip",
                status="pending",
            )
            db.add(review)
            db.commit()
            created_ids.append(review.id)

        run_zip_review_pipeline(created_ids[0], bad_zip)
        assert not bad_zip.exists()

        with SessionLocal() as db:
            failed = db.get(Review, created_ids[0])
            assert failed is not None
            assert failed.status == "failed"
            assert failed.error_message is not None
            assert "Path traversal" in failed.error_message
    finally:
        with SessionLocal() as db:
            for rid in created_ids:
                obj = db.get(Review, rid)
                if obj is not None:
                    db.delete(obj)
            db.commit()


def test_startup_recovery_marks_stale_jobs_failed_and_retry_recovers() -> None:
    created_ids = []
    try:
        with SessionLocal() as db:
            stale = Review(
                project_name="interrupted.py",
                review_type="quick",
                status="processing",
                files_total=1,
            )
            db.add(stale)
            db.flush()
            rf = ReviewFile(
                review_id=stale.id,
                file_path="interrupted.py",
                loc=2,
                content="def f(x=[]):\n    return x\n",
            )
            db.add(rf)
            db.commit()
            created_ids.append(stale.id)

        async def _run_lifespan():
            async with lifespan(app):
                pass

        asyncio.run(_run_lifespan())

        with SessionLocal() as db:
            recovered = db.get(Review, created_ids[0])
            assert recovered is not None
            assert recovered.status == "failed"
            assert "Server restarted" in (recovered.error_message or "")

        retry_existing_review_pipeline(created_ids[0], settings=Settings(openai_api_key=""))

        with SessionLocal() as db:
            retried = db.get(Review, created_ids[0])
            assert retried is not None
            assert retried.status == "completed"
            assert retried.high_count == 1
    finally:
        with SessionLocal() as db:
            for rid in created_ids:
                obj = db.get(Review, rid)
                if obj is not None:
                    db.delete(obj)
            db.commit()


def test_postgres_enforces_finding_belongs_to_same_review_as_file() -> None:
    created_ids = []
    try:
        with SessionLocal() as db:
            r1 = Review(project_name="r1", review_type="quick", status="completed")
            r2 = Review(project_name="r2", review_type="quick", status="completed")
            db.add_all([r1, r2])
            db.flush()
            created_ids.extend([r1.id, r2.id])

            f2 = ReviewFile(review_id=r2.id, file_path="a.py", loc=1, content="x = 1\n")
            db.add(f2)
            db.flush()

            bad_finding = Finding(
                review_id=r1.id,
                file_id=f2.id,  # Belongs to r2, NOT r1!
                rule_id="BUG-001",
                source="ast",
                severity="high",
                category="bug",
                confidence=90,
                title="Mismatch",
                summary="Should be blocked by PostgreSQL FK",
                line_start=1,
                line_end=1,
                code_snippet="x = 1",
                why_it_fails="x",
                production_impact="y",
                suggested_fix_title="z",
            )
            db.add(bad_finding)
            with pytest.raises(IntegrityError):
                db.flush()
            db.rollback()
    finally:
        with SessionLocal() as db:
            for rid in created_ids:
                obj = db.get(Review, rid)
                if obj is not None:
                    db.delete(obj)
            db.commit()
