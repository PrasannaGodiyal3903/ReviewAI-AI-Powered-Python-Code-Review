"""End-to-end API tests for Milestones 3C and 3D against live PostgreSQL."""

import asyncio
import io
from uuid import uuid4
import zipfile

import httpx
import pytest

from app.core.config import Settings, get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models import Review, ReviewFile


@pytest.fixture(autouse=True)
def _disable_live_openai_in_unit_api_tests(monkeypatch):
    """Keep offline API tests deterministic and separate from live OpenAI verification."""
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("OPENAI_BASE_URL", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _cleanup_reviews(review_ids: list) -> None:
    with SessionLocal() as db:
        for rid in review_ids:
            obj = db.get(Review, rid)
            if obj is not None:
                db.delete(obj)
        db.commit()


def _make_zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_quick_review_detail_finding_and_404_flows() -> None:
    created_ids = []

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. Submit quick review
            res = await client.post(
                "/api/reviews/quick",
                json={
                    "filename": "auth_check.py",
                    "code": "import jwt\ndef verify(t):\n    return jwt.decode(t, 'sec', algorithms=['HS256', 'none'])\n",
                    "python_version": "Python 3.12",
                    "ruleset": "OWASP + PEP8",
                },
            )
            assert res.status_code == 201
            body = res.json()
            rid = body["review_id"]
            created_ids.append(rid)
            assert body["status"] == "completed"
            assert body["total_findings"] >= 1

            # 2. Fetch full review detail
            detail_res = await client.get(f"/api/reviews/{rid}")
            assert detail_res.status_code == 200
            detail = detail_res.json()
            assert detail["project_name"] == "auth_check.py"
            assert detail["health_score_is_heuristic"] is True
            assert len(detail["files"]) == 1
            assert len(detail["findings"]) >= 1
            finding_id = detail["findings"][0]["id"]

            # 3. Filter validation
            bad_filter = await client.get(f"/api/reviews/{rid}?severity=invalid")
            assert bad_filter.status_code == 400

            # 4. Fetch individual finding detail
            f_res = await client.get(f"/api/findings/{finding_id}")
            assert f_res.status_code == 200
            f_detail = f_res.json()
            assert f_detail["file_path"] == "auth_check.py"
            assert f_detail["rule_id"] == "SEC-005"
            assert "jwt.decode" in f_detail["code_snippet"]

            # 5. Unknown IDs return 404
            missing = uuid4()
            assert (await client.get(f"/api/reviews/{missing}")).status_code == 404
            assert (await client.get(f"/api/findings/{missing}")).status_code == 404

    try:
        asyncio.run(_run())
    finally:
        _cleanup_reviews(created_ids)


def test_quick_review_rejects_empty_and_oversized_files() -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        max_single_file_bytes=40,
        openai_api_key="",
    )

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            empty_res = await client.post(
                "/api/reviews/quick",
                json={"filename": "empty.py", "code": "   \n"},
            )
            assert empty_res.status_code == 422

            big_res = await client.post(
                "/api/reviews/quick",
                json={"filename": "big.py", "code": "x = 'more than forty bytes of python code'\n"},
            )
            assert big_res.status_code == 413

    try:
        asyncio.run(_run())
    finally:
        app.dependency_overrides.clear()


def test_project_zip_upload_status_and_validation_errors(monkeypatch) -> None:
    created_ids = []
    # Prevent BackgroundTasks from spawning real OpenAI calls while still running full ZIP pipeline.
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()

    zip_bytes = _make_zip_bytes(
        {
            "src/mod.py": b"def add(x, buf=[]):\n    buf.append(x)\n    return buf\n",
        }
    )

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # Non-.zip rejected
            bad_ext = await client.post(
                "/api/reviews/project",
                files={"file": ("code.py", b"x = 1", "text/plain")},
            )
            assert bad_ext.status_code == 400

            # Invalid ZIP signature rejected
            bad_zip = await client.post(
                "/api/reviews/project",
                files={"file": ("fake.zip", b"not-a-zip", "application/zip")},
            )
            assert bad_zip.status_code == 400

            # Valid ZIP accepted (202) and background task runs cleanly inside ASGI lifespan/request
            ok_res = await client.post(
                "/api/reviews/project",
                files={"file": ("demo-app.zip", zip_bytes, "application/zip")},
                data={"project_name": "demo-app", "ruleset": "OWASP + PEP8"},
            )
            assert ok_res.status_code == 202
            accepted = ok_res.json()
            rid = accepted["review_id"]
            created_ids.append(rid)
            assert accepted["project_name"] == "demo-app"
            assert len(accepted["archive_sha256"]) == 64

            status_res = await client.get(f"/api/reviews/{rid}/status")
            assert status_res.status_code == 200
            status_body = status_res.json()
            assert status_body["status"] in {"pending", "processing", "completed"}
            assert "stage_label" in status_body

    try:
        asyncio.run(_run())
    finally:
        _cleanup_reviews(created_ids)


def test_project_upload_enforces_upload_size_limit() -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(max_upload_mb=0)

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            res = await client.post(
                "/api/reviews/project",
                files={"file": ("too_big.zip", b"PK\x03\x04abc", "application/zip")},
            )
            assert res.status_code == 413

    try:
        asyncio.run(_run())
    finally:
        app.dependency_overrides.clear()


def test_retry_endpoint_handles_status_conflicts_and_valid_retry() -> None:
    created_ids = []
    with SessionLocal() as db:
        completed = Review(project_name="done.py", review_type="quick", status="completed")
        failed_empty = Review(project_name="no_files.zip", review_type="zip", status="failed")
        failed_with_file = Review(
            project_name="retryable.py",
            review_type="quick",
            status="failed",
            files_total=1,
        )
        db.add_all([completed, failed_empty, failed_with_file])
        db.flush()
        db.add(
            ReviewFile(
                review_id=failed_with_file.id,
                file_path="retryable.py",
                loc=2,
                content="def f(a=[]):\n    return a\n",
            )
        )
        db.commit()
        created_ids.extend([completed.id, failed_empty.id, failed_with_file.id])

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            r1 = await client.post(f"/api/reviews/{created_ids[0]}/retry")
            assert r1.status_code == 409

            r2 = await client.post(f"/api/reviews/{created_ids[1]}/retry")
            assert r2.status_code == 400

            r3 = await client.post(f"/api/reviews/{created_ids[2]}/retry")
            assert r3.status_code == 202
            assert r3.json()["status"] == "pending"

    try:
        asyncio.run(_run())
    finally:
        _cleanup_reviews(created_ids)


def test_dashboard_summary_and_review_history_filters_and_pagination() -> None:
    created_ids = []
    token = uuid4().hex[:8]
    with SessionLocal() as db:
        r_quick = Review(
            project_name=f"alpha_{token}.py",
            review_type="quick",
            status="completed",
            files_total=1,
            total_loc=20,
            medium_count=2,
            health_score=94,
        )
        r_zip = Review(
            project_name=f"beta_{token}",
            review_type="zip",
            archive_filename=f"beta_{token}.zip",
            status="completed",
            files_total=5,
            total_loc=100,
            critical_count=1,
            high_count=1,
            health_score=90,
        )
        db.add_all([r_quick, r_zip])
        db.commit()
        created_ids.extend([r_quick.id, r_zip.id])

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            dash_res = await client.get("/api/dashboard/summary")
            assert dash_res.status_code == 200
            dash = dash_res.json()
            assert dash["total_reviews"] >= 2
            assert dash["total_files_analyzed"] >= 6
            assert dash["total_loc_scanned"] >= 120
            assert dash["total_issues_detected"] >= 4
            assert len(dash["recent_reviews"]) >= 2

            # Search & type filters
            all_res = await client.get(f"/api/reviews?search={token}&type=all&page=1&page_size=10")
            assert all_res.status_code == 200
            assert all_res.json()["total"] == 2

            zip_only = await client.get(f"/api/reviews?search={token}&type=zip")
            assert zip_only.status_code == 200
            assert zip_only.json()["total"] == 1
            assert zip_only.json()["items"][0]["project_name"] == f"beta_{token}"

            paged = await client.get(f"/api/reviews?search={token}&page=2&page_size=1")
            assert paged.status_code == 200
            assert paged.json()["total"] == 2
            assert len(paged.json()["items"]) == 1

    try:
        asyncio.run(_run())
    finally:
        _cleanup_reviews(created_ids)


def test_syntax_error_quick_review_has_null_health_score_and_combined_filters() -> None:
    created_ids = []

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. Broken syntax Quick Review -> health_score is None and parse_error is recorded
            syn = await client.post(
                "/api/reviews/quick",
                json={"filename": "broken.py", "code": "def oops(:\n    pass\n"},
            )
            assert syn.status_code == 201
            syn_body = syn.json()
            created_ids.append(syn_body["review_id"])
            assert syn_body["health_score"] is None

            syn_detail = (await client.get(f"/api/reviews/{syn_body['review_id']}")).json()
            assert syn_detail["health_score"] is None
            assert "SyntaxError" in (syn_detail["files"][0]["parse_error"] or "")

            # 2. Combined severity + file_id + source filters on valid review
            ok = await client.post(
                "/api/reviews/quick",
                json={
                    "filename": "mix.py",
                    "code": "import json\ndef f(a=[]):\n    return a\n",
                },
            )
            ok_id = ok.json()["review_id"]
            created_ids.append(ok_id)
            detail = (await client.get(f"/api/reviews/{ok_id}")).json()
            fid = detail["files"][0]["id"]

            combo = await client.get(
                f"/api/reviews/{ok_id}?severity=high&file_id={fid}&source=ast"
            )
            assert combo.status_code == 200
            assert len(combo.json()["findings"]) == 1
            assert combo.json()["findings"][0]["rule_id"] == "BUG-001"

            bad_src = await client.get(f"/api/reviews/{ok_id}?source=bogus")
            assert bad_src.status_code == 400

            # 3. Out-of-range page returns empty items cleanly
            empty_page = await client.get("/api/reviews?page=999&page_size=10")
            assert empty_page.status_code == 200
            assert empty_page.json()["items"] == []

    try:
        asyncio.run(_run())
    finally:
        _cleanup_reviews(created_ids)


def test_security_edge_cases_ilike_null_filename_and_invalid_uuids() -> None:
    created_ids = []

    async def _run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Null byte or dotdot filenames rejected
            for bad_name in ("evil\x00.py", "..", "."):
                resp = await client.post(
                    "/api/reviews/quick",
                    json={"filename": bad_name, "code": "x = 1\n"},
                )
                assert resp.status_code == 422

            # 2. Invalid UUID path parameters return 422 cleanly
            assert (await client.get("/api/reviews/not-a-uuid")).status_code == 422
            assert (await client.get("/api/findings/not-a-uuid")).status_code == 422

            # 3. Search ILIKE escapes SQL wildcards ('%' and '_') literally
            r1 = await client.post(
                "/api/reviews/quick",
                json={"filename": "alpha_100%_check.py", "code": "x = 1\n"},
            )
            r2 = await client.post(
                "/api/reviews/quick",
                json={"filename": "beta_regular.py", "code": "x = 1\n"},
            )
            assert r1.status_code == 201 and r2.status_code == 201
            created_ids.extend([r1.json()["review_id"], r2.json()["review_id"]])

            pct_search = await client.get("/api/reviews", params={"search": "100%"})
            assert pct_search.status_code == 200
            names = [item["project_name"] for item in pct_search.json()["items"]]
            assert "alpha_100%_check.py" in names
            assert "beta_regular.py" not in names

    try:
        asyncio.run(_run())
    finally:
        _cleanup_reviews(created_ids)
