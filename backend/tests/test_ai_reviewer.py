"""Unit tests for Milestone 3A: OpenAI structured output reviewer & validation."""

from types import SimpleNamespace

import httpx2
import openai
from openai.lib._parsing import type_to_response_format_param

from app.core.config import Settings
from app.db.session import SessionLocal
from app.models import Review
from app.services.ai_reviewer import (
    AIFileReviewPayload,
    AIReviewerConfig,
    _AIEnrichmentItem,
    _AIFindingItem,
    review_file_with_ai,
    sanitize_error_message,
)
from app.services.ast_analyzer import analyze_python_source
from app.services.review_pipeline import run_quick_review


class _FakeOpenAIClient:
    """Test double mimicking client.chat.completions.parse(...)."""

    def __init__(self, parsed: AIFileReviewPayload | None = None, exc: Exception | None = None) -> None:
        self._parsed = parsed
        self._exc = exc
        self.chat = SimpleNamespace(completions=SimpleNamespace(parse=self._parse))

    def _parse(self, **_kwargs):
        if self._exc is not None:
            raise self._exc
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(parsed=self._parsed))]
        )


SAMPLE_SOURCE = (
    "from sqlalchemy import text\n"
    "def get_user(db, user_id: str):\n"
    "    sql = f\"SELECT * FROM users WHERE id = '{user_id}'\"\n"
    "    return db.execute(text(sql))\n"
    "\n"
    "def divide_items(total: int, count: int) -> float:\n"
    "    return total / count\n"
)


def test_openai_structured_output_schema_compiles() -> None:
    """Verify AIFileReviewPayload produces a valid OpenAI response_format schema."""
    schema_param = type_to_response_format_param(AIFileReviewPayload)
    assert schema_param["type"] == "json_schema"
    assert schema_param["json_schema"]["strict"] is True


def test_valid_ai_enrichment_and_finding_accepted_with_source_snippet() -> None:
    ast_res = analyze_python_source(SAMPLE_SOURCE, "src/users.py")
    assert len(ast_res.findings) == 1  # SEC-001

    payload = AIFileReviewPayload(
        ast_enrichments=[
            _AIEnrichmentItem(
                ast_index=0,
                why_it_fails="user_id is interpolated directly into SQL text.",
                production_impact="Allows arbitrary SQL execution.",
                suggested_fix_title="Bind user_id as a SQL parameter",
                suggested_code='return db.execute(text("SELECT * FROM users WHERE id = :user_id"), {"user_id": user_id})',
            )
        ],
        ai_findings=[
            _AIFindingItem(
                file_path="src/users.py",
                rule_id="AI-001",
                cwe_id="CWE-369",
                severity="medium",
                category="bug",
                confidence=88,
                title="Unchecked division by zero in divide_items",
                summary="count is not checked before division.",
                line_start=6,
                line_end=7,
                why_it_fails="If count == 0, total / count raises ZeroDivisionError.",
                production_impact="Unhandled 500 error on empty batches.",
                suggested_fix_title="Guard against count == 0",
                suggested_code="if count == 0:\n    return 0.0\nreturn total / count",
            )
        ],
    )

    res = review_file_with_ai(
        file_path="src/users.py",
        source=SAMPLE_SOURCE,
        ast_findings=ast_res.findings,
        config=AIReviewerConfig(api_key="sk-test-unused"),
        client=_FakeOpenAIClient(parsed=payload),
    )

    assert res.ai_warning is None
    assert res.rejected_ai_count == 0
    assert len(res.findings) == 2

    enriched_ast = res.findings[0]
    assert enriched_ast.source == "ast+ai"
    assert enriched_ast.rule_id == "SEC-001"
    assert "arbitrary SQL execution" in enriched_ast.production_impact

    ai_finding = res.findings[1]
    assert ai_finding.source == "ai"
    assert ai_finding.rule_id == "AI-001"
    # Snippet is sliced strictly from SAMPLE_SOURCE lines 6-7 (plus context), never AI-supplied.
    assert "def divide_items(total: int, count: int)" in ai_finding.code_snippet
    assert "return total / count" in ai_finding.code_snippet


def test_invalid_ai_findings_are_rejected_and_ast_preserved() -> None:
    ast_res = analyze_python_source(SAMPLE_SOURCE, "src/users.py")

    bad_payload = AIFileReviewPayload(
        ast_enrichments=[],
        ai_findings=[
            # Wrong file path
            _AIFindingItem(
                file_path="src/other_file.py",
                rule_id="AI-1",
                cwe_id=None,
                severity="high",
                category="bug",
                confidence=80,
                title="Wrong file",
                summary="Should reject.",
                line_start=1,
                line_end=2,
                why_it_fails="x",
                production_impact="y",
                suggested_fix_title="z",
                suggested_code=None,
            ),
            # Line out of range (file has 7 lines)
            _AIFindingItem(
                file_path="src/users.py",
                rule_id="AI-2",
                cwe_id=None,
                severity="high",
                category="bug",
                confidence=80,
                title="Out of range",
                summary="Should reject.",
                line_start=50,
                line_end=55,
                why_it_fails="x",
                production_impact="y",
                suggested_fix_title="z",
                suggested_code=None,
            ),
            # Inverted line range
            _AIFindingItem(
                file_path="src/users.py",
                rule_id="AI-3",
                cwe_id=None,
                severity="high",
                category="bug",
                confidence=80,
                title="Inverted lines",
                summary="Should reject.",
                line_start=6,
                line_end=3,
                why_it_fails="x",
                production_impact="y",
                suggested_fix_title="z",
                suggested_code=None,
            ),
            # Invalid severity & category
            _AIFindingItem(
                file_path="src/users.py",
                rule_id="AI-4",
                cwe_id=None,
                severity="extreme",
                category="style-nit",
                confidence=80,
                title="Bad enum",
                summary="Should reject.",
                line_start=6,
                line_end=7,
                why_it_fails="x",
                production_impact="y",
                suggested_fix_title="z",
                suggested_code=None,
            ),
            # Empty required fields
            _AIFindingItem(
                file_path="src/users.py",
                rule_id="AI-5",
                cwe_id=None,
                severity="low",
                category="quality",
                confidence=80,
                title="   ",
                summary="",
                line_start=6,
                line_end=7,
                why_it_fails="x",
                production_impact="y",
                suggested_fix_title="z",
                suggested_code=None,
            ),
        ],
    )

    res = review_file_with_ai(
        file_path="src/users.py",
        source=SAMPLE_SOURCE,
        ast_findings=ast_res.findings,
        config=AIReviewerConfig(api_key="sk-test-unused"),
        client=_FakeOpenAIClient(parsed=bad_payload),
    )

    assert res.rejected_ai_count == 5
    assert res.ai_warning is not None and "Discarded 5" in res.ai_warning
    assert len(res.findings) == 1
    assert res.findings[0].source == "ast"
    assert res.findings[0].rule_id == "SEC-001"


def test_unrelated_suggested_code_is_stripped() -> None:
    ast_res = analyze_python_source(SAMPLE_SOURCE, "src/users.py")

    payload = AIFileReviewPayload(
        ast_enrichments=[],
        ai_findings=[
            _AIFindingItem(
                file_path="src/users.py",
                rule_id="AI-002",
                cwe_id=None,
                severity="low",
                category="quality",
                confidence=75,
                title="Missing docstring",
                summary="Add docstring to divide_items.",
                line_start=6,
                line_end=7,
                why_it_fails="Public function lacks documentation.",
                production_impact="Reduces maintainability.",
                suggested_fix_title="Add docstring",
                suggested_code="function unrelatedJavascriptCode() { return totallyDifferentSymbol; }",
            )
        ],
    )

    res = review_file_with_ai(
        file_path="src/users.py",
        source=SAMPLE_SOURCE,
        ast_findings=ast_res.findings,
        config=AIReviewerConfig(api_key="sk-test-unused"),
        client=_FakeOpenAIClient(parsed=payload),
    )

    ai_items = [f for f in res.findings if f.source == "ai"]
    assert len(ai_items) == 1
    assert ai_items[0].suggested_code is None


def test_missing_api_key_or_openai_error_preserves_ast_and_redacts_secrets() -> None:
    ast_res = analyze_python_source(SAMPLE_SOURCE, "src/users.py")

    # 1. Missing API key
    no_key_res = review_file_with_ai(
        file_path="src/users.py",
        source=SAMPLE_SOURCE,
        ast_findings=ast_res.findings,
        config=AIReviewerConfig(api_key=""),
    )
    assert len(no_key_res.findings) == 1
    assert no_key_res.findings[0].source == "ast"
    assert no_key_res.ai_warning is not None and "OPENAI_API_KEY" in no_key_res.ai_warning

    # 2. Exception containing secret API key
    secret = "sk-proj-supersecretkey1234567890"
    err_res = review_file_with_ai(
        file_path="src/users.py",
        source=SAMPLE_SOURCE,
        ast_findings=ast_res.findings,
        config=AIReviewerConfig(api_key=secret),
        client=_FakeOpenAIClient(exc=TimeoutError(f"Request timed out using key {secret}")),
    )
    assert len(err_res.findings) == 1
    assert err_res.findings[0].source == "ast"
    assert err_res.ai_warning is not None
    assert secret not in err_res.ai_warning
    assert "sk-proj-" not in err_res.ai_warning
    assert "[REDACTED" in err_res.ai_warning

    # Direct helper check
    sanitized = sanitize_error_message(RuntimeError("Bearer sk-abcdef12345678 failed"))
    assert "sk-abcdef12345678" not in sanitized
    sanitized_gemini = sanitize_error_message(
        RuntimeError("Key AIzaSyDummyGeminiKey1234567890abcdefg failed")
    )
    assert "AIzaSyDummyGeminiKey" not in sanitized_gemini


def test_openai_timeout_ratelimit_unavailable_and_malformed_preserve_ast() -> None:
    ast_res = analyze_python_source(SAMPLE_SOURCE, "src/users.py")
    assert len(ast_res.findings) == 1

    fake_req = httpx2.Request("POST", "https://api.openai.com/v1/chat/completions")
    fake_resp = httpx2.Response(429, request=fake_req)
    secret = "sk-proj-testsecret987654321"

    failure_clients = [
        ("timeout", _FakeOpenAIClient(exc=openai.APITimeoutError(request=fake_req))),
        (
            "rate_limit",
            _FakeOpenAIClient(
                exc=openai.RateLimitError(
                    message=f"Rate limit exceeded for {secret}",
                    response=fake_resp,
                    body=None,
                )
            ),
        ),
        ("unavailable", _FakeOpenAIClient(exc=openai.APIConnectionError(request=fake_req))),
        ("malformed_none", _FakeOpenAIClient(parsed=None)),
    ]

    for label, client in failure_clients:
        res = review_file_with_ai(
            file_path="src/users.py",
            source=SAMPLE_SOURCE,
            ast_findings=ast_res.findings,
            config=AIReviewerConfig(api_key=secret),
            client=client,
        )
        assert len(res.findings) == 1, f"{label} dropped AST findings"
        assert res.findings[0].source == "ast"
        assert res.findings[0].rule_id == "SEC-001"
        assert res.ai_warning is not None
        assert secret not in res.ai_warning


def test_pipeline_completes_with_ast_and_warning_when_openai_fails() -> None:
    fake_req = httpx2.Request("POST", "https://api.openai.com/v1/chat/completions")
    created_id = None
    try:
        with SessionLocal() as db:
            review = run_quick_review(
                db,
                filename="users.py",
                code=SAMPLE_SOURCE,
                settings=Settings(openai_api_key="sk-fake-key-for-test"),
                ai_client=_FakeOpenAIClient(exc=openai.APIConnectionError(request=fake_req)),
            )
            created_id = review.id
            assert review.status == "completed"
            assert review.critical_count == 1
            assert review.ai_warning is not None
            assert "AST findings preserved" in review.ai_warning
    finally:
        if created_id is not None:
            with SessionLocal() as db:
                obj = db.get(Review, created_id)
                if obj is not None:
                    db.delete(obj)
                db.commit()


def test_json_fallback_when_provider_rejects_json_schema_and_preserves_validation() -> None:
    ast_res = analyze_python_source(SAMPLE_SOURCE, "src/users.py")
    fake_req = httpx2.Request("POST", "https://tokenrouter.ai.id/v1/chat/completions")
    fake_bad_req = httpx2.Response(400, request=fake_req)

    valid_json_text = """```json
{
  "ast_enrichments": [
    {
      "ast_index": 0,
      "why_it_fails": "Interpolated SQL string allows injection.",
      "production_impact": "Full table compromise.",
      "suggested_fix_title": "Use bound parameters",
      "suggested_code": "return db.execute(text(\\"SELECT * FROM users WHERE id = :id\\"), {\\"id\\": user_id})"
    }
  ],
  "ai_findings": [
    {
      "file_path": "src/users.py",
      "rule_id": "AI-001",
      "cwe_id": "CWE-369",
      "severity": "medium",
      "category": "bug",
      "confidence": 85,
      "title": "Possible ZeroDivisionError",
      "summary": "count can be zero.",
      "line_start": 6,
      "line_end": 7,
      "why_it_fails": "No guard before division.",
      "production_impact": "Unhandled exception.",
      "suggested_fix_title": "Check count == 0",
      "suggested_code": "if count == 0:\\n    return 0.0\\nreturn total / count"
    }
  ]
}
```"""

    class _CompatibleProviderClient:
        def __init__(self, json_text: str) -> None:
            self._json_text = json_text
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(parse=self._parse, create=self._create)
            )

        def _parse(self, **_kwargs):
            raise openai.BadRequestError(
                message="json_schema response_format unsupported",
                response=fake_bad_req,
                body=None,
            )

        def _create(self, **_kwargs):
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=self._json_text))]
            )

    res = review_file_with_ai(
        file_path="src/users.py",
        source=SAMPLE_SOURCE,
        ast_findings=ast_res.findings,
        config=AIReviewerConfig(
            api_key="tr-test-key",
            base_url="https://tokenrouter.ai.id/v1",
            model="deepseek/deepseek-v4.1-flash-1017-free",
        ),
        client=_CompatibleProviderClient(valid_json_text),
    )
    assert res.ai_warning is None
    assert [f.source for f in res.findings] == ["ast+ai", "ai"]

    bad_res = review_file_with_ai(
        file_path="src/users.py",
        source=SAMPLE_SOURCE,
        ast_findings=ast_res.findings,
        config=AIReviewerConfig(
            api_key="tr-test-key",
            base_url="https://tokenrouter.ai.id/v1",
            model="deepseek/deepseek-v4.1-flash-1017-free",
        ),
        client=_CompatibleProviderClient("not valid json at all"),
    )
    assert [f.source for f in bad_res.findings] == ["ast"]
    assert bad_res.ai_warning is not None and "AST findings preserved" in bad_res.ai_warning
