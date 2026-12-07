"""OpenAI structured-output code reviewer with strict validation and AST fallback.

Design principles:
- Independent of FastAPI and SQLAlchemy so it can be unit-tested cleanly.
- Uses Pydantic models with OpenAI Structured Outputs (`chat.completions.parse`).
- Strictly validates every AI-generated finding against actual file paths,
  line bounds, allowed severities/categories, and required fields.
- Always slices displayed `code_snippet` from the original source file; never
  trusts AI-provided snippets.
- Always preserves all deterministic AST findings if OpenAI is unconfigured,
  times out, errors, or returns invalid output, recording a safe `ai_warning`.
- Redacts API keys from any error messages before logging or returning.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import keyword
import logging
import re
from typing import Any

from openai import BadRequestError, OpenAI, UnprocessableEntityError
from pydantic import BaseModel, ConfigDict

from app.services.ast_analyzer import ASTFinding, extract_snippet

logger = logging.getLogger(__name__)

VALID_SEVERITIES = frozenset({"critical", "high", "medium", "low"})
VALID_CATEGORIES = frozenset({"security", "bug", "performance", "quality"})
_IDENT_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]{2,}\b")
_API_KEY_RE = re.compile(r"(?:sk-[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{20,})")
_BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9._-]{8,}", re.IGNORECASE)


class _AIEnrichmentItem(BaseModel):
    """Structured AI explanation & patch for an existing AST finding."""

    model_config = ConfigDict(extra="forbid")

    ast_index: int
    why_it_fails: str
    production_impact: str
    suggested_fix_title: str
    suggested_code: str | None


class _AIFindingItem(BaseModel):
    """Structured AI-discovered finding (validated strictly before acceptance)."""

    model_config = ConfigDict(extra="forbid")

    file_path: str
    rule_id: str
    cwe_id: str | None
    severity: str
    category: str
    confidence: int
    title: str
    summary: str
    line_start: int
    line_end: int
    why_it_fails: str
    production_impact: str
    suggested_fix_title: str
    suggested_code: str | None


class AIFileReviewPayload(BaseModel):
    """Top-level structured output schema requested from OpenAI."""

    model_config = ConfigDict(extra="forbid")

    ast_enrichments: list[_AIEnrichmentItem]
    ai_findings: list[_AIFindingItem]


@dataclass(frozen=True)
class AIReviewerConfig:
    """Configuration for OpenAI or OpenAI-compatible code review requests."""

    api_key: str = ""
    base_url: str = ""
    model: str = "gpt-4o-mini"
    timeout_seconds: float = 30.0
    max_source_chars: int = 24_000
    max_ai_findings_per_file: int = 8


@dataclass(frozen=True)
class ReviewedFinding:
    """Unified finding representation ready for persistence in Milestone 3B."""

    rule_id: str
    category: str
    severity: str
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
    cwe_id: str | None = None
    source: str = "ast"  # 'ast' | 'ai' | 'ast+ai'


@dataclass
class AIReviewResult:
    """Combined AST + validated AI findings for one Python file."""

    findings: list[ReviewedFinding]
    ai_warning: str | None = None
    rejected_ai_count: int = 0


def sanitize_error_message(exc: Exception, api_key: str = "") -> str:
    """Remove any API key tokens from exception text before logging or returning."""
    msg = str(exc).strip() or type(exc).__name__
    if api_key:
        msg = msg.replace(api_key, "[REDACTED]")
    msg = _API_KEY_RE.sub("[REDACTED_KEY]", msg)
    msg = _BEARER_RE.sub("Bearer [REDACTED_KEY]", msg)
    return msg.splitlines()[0][:240]


def _ast_to_reviewed(f: ASTFinding) -> ReviewedFinding:
    return ReviewedFinding(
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


def _normalize_path(path_value: str) -> str:
    cleaned = path_value.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def _extract_non_keyword_identifiers(text: str) -> set[str]:
    return {
        tok
        for tok in _IDENT_RE.findall(text)
        if not keyword.iskeyword(tok)
    }


def _validate_suggested_code(suggested_code: str | None, source_identifiers: set[str]) -> str | None:
    """Return cleaned suggested_code if non-empty and relevant to the file, else None."""
    if suggested_code is None:
        return None
    cleaned = suggested_code.strip()
    if not cleaned:
        return None
    if source_identifiers:
        patch_identifiers = _extract_non_keyword_identifiers(cleaned)
        if patch_identifiers and not (patch_identifiers & source_identifiers):
            return None
    return cleaned


def _build_numbered_source(source: str, max_chars: int) -> str:
    """Prefix lines with 1-indexed line numbers so the model references accurate bounds."""
    truncated = source[:max_chars]
    numbered = [f"{idx}: {line}" for idx, line in enumerate(truncated.splitlines(), start=1)]
    return "\n".join(numbered)


def _build_messages(
    *,
    file_path: str,
    source: str,
    ast_findings: list[ASTFinding],
    ruleset: str,
    max_source_chars: int,
) -> list[dict[str, str]]:
    numbered_code = _build_numbered_source(source, max_source_chars)
    ast_summary_lines = [
        (
            f"- ast_index={idx} | {f.rule_id} | L{f.line_start}-L{f.line_end} | "
            f"{f.severity} | {f.title}"
        )
        for idx, f in enumerate(ast_findings)
    ]
    ast_block = "\n".join(ast_summary_lines) if ast_summary_lines else "None"

    system_prompt = (
        "You are ReviewAI, a senior Python security and reliability reviewer. "
        "Analyze ONLY the provided numbered Python file. "
        "1) For each listed AST finding (by ast_index), provide concise technical "
        "why_it_fails, production_impact, suggested_fix_title, and suggested_code. "
        "2) Optionally report additional genuine bugs, security risks, or performance "
        "issues not already covered by AST findings. "
        "Use exact 1-indexed line_start and line_end present in the file and the exact file_path. "
        "Allowed severities: critical, high, medium, low. "
        "Allowed categories: security, bug, performance, quality."
    )
    user_prompt = (
        f"File path: {file_path}\n"
        f"Ruleset: {ruleset}\n\n"
        f"Existing AST findings to enrich:\n{ast_block}\n\n"
        f"Numbered Python source:\n```python\n{numbered_code}\n```"
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def _validate_and_merge(
    *,
    file_path: str,
    source: str,
    ast_findings: list[ASTFinding],
    payload: AIFileReviewPayload,
    allowed_file_paths: set[str],
    max_ai_findings: int,
) -> AIReviewResult:
    """Validate structured AI output against original file content and merge with AST findings."""
    lines = source.splitlines()
    total_lines = len(lines)
    norm_target = _normalize_path(file_path)
    norm_allowed = {_normalize_path(p) for p in allowed_file_paths}
    source_identifiers = _extract_non_keyword_identifiers(source)

    merged = [_ast_to_reviewed(f) for f in ast_findings]

    # 1. Apply validated enrichments to matching AST findings.
    for enrich in payload.ast_enrichments:
        if not (0 <= enrich.ast_index < len(merged)):
            continue
        why = enrich.why_it_fails.strip()
        impact = enrich.production_impact.strip()
        fix_title = enrich.suggested_fix_title.strip()
        if not (why and impact and fix_title):
            continue
        patch = _validate_suggested_code(enrich.suggested_code, source_identifiers)
        existing = merged[enrich.ast_index]
        merged[enrich.ast_index] = replace(
            existing,
            why_it_fails=why,
            production_impact=impact,
            suggested_fix_title=fix_title,
            suggested_code=patch if patch is not None else existing.suggested_code,
            source="ast+ai",
        )

    # 2. Validate any additional AI-discovered findings.
    rejected_count = 0
    accepted_ai = 0
    existing_ast_spans = {(f.category, f.line_start) for f in merged}

    for item in payload.ai_findings:
        if accepted_ai >= max_ai_findings:
            break

        norm_item_path = _normalize_path(item.file_path)
        if norm_item_path != norm_target or norm_item_path not in norm_allowed:
            rejected_count += 1
            continue

        if total_lines == 0 or item.line_start < 1 or item.line_end < item.line_start or item.line_end > total_lines:
            rejected_count += 1
            continue

        severity = item.severity.strip().lower()
        category = item.category.strip().lower()
        if severity not in VALID_SEVERITIES or category not in VALID_CATEGORIES:
            rejected_count += 1
            continue

        if not (0 <= item.confidence <= 100):
            rejected_count += 1
            continue

        rule_id = item.rule_id.strip()[:32]
        title = item.title.strip()[:255]
        summary = item.summary.strip()
        why = item.why_it_fails.strip()
        impact = item.production_impact.strip()
        fix_title = item.suggested_fix_title.strip()[:255]

        if not (rule_id and title and summary and why and impact and fix_title):
            rejected_count += 1
            continue

        if (category, item.line_start) in existing_ast_spans:
            continue

        # Always slice code_snippet from the original source file—never trust AI snippets.
        authoritative_snippet = extract_snippet(lines, item.line_start, item.line_end)
        validated_patch = _validate_suggested_code(item.suggested_code, source_identifiers)
        cwe = item.cwe_id.strip()[:32] if item.cwe_id and item.cwe_id.strip() else None

        merged.append(
            ReviewedFinding(
                rule_id=rule_id,
                category=category,
                severity=severity,
                confidence=item.confidence,
                title=title,
                summary=summary,
                line_start=item.line_start,
                line_end=item.line_end,
                code_snippet=authoritative_snippet,
                why_it_fails=why,
                production_impact=impact,
                suggested_fix_title=fix_title,
                suggested_code=validated_patch,
                cwe_id=cwe,
                source="ai",
            )
        )
        accepted_ai += 1

    warning: str | None = None
    if rejected_count > 0:
        warning = f"Discarded {rejected_count} invalid AI finding(s) that failed source validation."

    return AIReviewResult(
        findings=merged,
        ai_warning=warning,
        rejected_ai_count=rejected_count,
    )


def _extract_json_object_text(raw_content: str) -> str:
    """Strip optional markdown fences from JSON completion text."""
    text = raw_content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].strip().startswith("```"):
            text = "\n".join(lines[1:-1]).strip()
    return text


def _parse_payload_from_content(raw_content: Any) -> AIFileReviewPayload | None:
    if not isinstance(raw_content, str) or not raw_content.strip():
        return None
    cleaned = _extract_json_object_text(raw_content)
    return AIFileReviewPayload.model_validate_json(cleaned)


def _request_structured_payload(
    openai_client: Any,
    *,
    config: AIReviewerConfig,
    messages: list[dict[str, str]],
) -> AIFileReviewPayload:
    """Request AIFileReviewPayload via strict structured outputs, with JSON-mode fallback."""
    try:
        completion = openai_client.chat.completions.parse(
            model=config.model,
            messages=messages,
            response_format=AIFileReviewPayload,
            timeout=config.timeout_seconds,
        )
        message = completion.choices[0].message
        parsed = getattr(message, "parsed", None)
        if isinstance(parsed, AIFileReviewPayload):
            return parsed
        fallback_parsed = _parse_payload_from_content(getattr(message, "content", None))
        if fallback_parsed is not None:
            return fallback_parsed
        raise ValueError("OpenAI response did not produce a valid AIFileReviewPayload.")
    except (BadRequestError, UnprocessableEntityError):
        create_fn = getattr(openai_client.chat.completions, "create", None)
        if not callable(create_fn):
            raise

    # Provider rejected strict json_schema; fall back to JSON-object / plain JSON + local Pydantic validation.
    schema_hint = (
        "\nReturn ONLY a valid JSON object matching this exact schema: "
        '{"ast_enrichments":[{"ast_index":0,"why_it_fails":"...","production_impact":"...",'
        '"suggested_fix_title":"...","suggested_code":null}],'
        '"ai_findings":[{"file_path":"...","rule_id":"AI-001","cwe_id":null,'
        '"severity":"medium","category":"bug","confidence":80,"title":"...",'
        '"summary":"...","line_start":1,"line_end":1,"why_it_fails":"...",'
        '"production_impact":"...","suggested_fix_title":"...","suggested_code":null}]}.'
    )
    json_messages = [
        {"role": messages[0]["role"], "content": messages[0]["content"] + schema_hint},
        *messages[1:],
    ]

    try:
        completion = openai_client.chat.completions.create(
            model=config.model,
            messages=json_messages,
            response_format={"type": "json_object"},
            timeout=config.timeout_seconds,
        )
    except (BadRequestError, UnprocessableEntityError):
        completion = openai_client.chat.completions.create(
            model=config.model,
            messages=json_messages,
            timeout=config.timeout_seconds,
        )

    parsed_fallback = _parse_payload_from_content(getattr(completion.choices[0].message, "content", None))
    if parsed_fallback is None:
        raise ValueError("Provider JSON fallback did not return valid AIFileReviewPayload JSON.")
    return parsed_fallback


def review_file_with_ai(
    *,
    file_path: str,
    source: str,
    ast_findings: list[ASTFinding],
    config: AIReviewerConfig,
    ruleset: str = "OWASP + PEP8",
    allowed_file_paths: set[str] | None = None,
    client: Any | None = None,
) -> AIReviewResult:
    """Enrich AST findings and optionally detect semantic issues via OpenAI-compatible API.

    If OpenAI is unconfigured, times out, fails, or returns invalid output,
    all AST findings are preserved with a descriptive `ai_warning`.
    """
    baseline = [_ast_to_reviewed(f) for f in ast_findings]
    allowed = allowed_file_paths if allowed_file_paths is not None else {file_path}

    if not source.strip():
        return AIReviewResult(findings=baseline)

    if client is None and not config.api_key.strip():
        return AIReviewResult(
            findings=baseline,
            ai_warning="OPENAI_API_KEY is not configured; showing deterministic AST findings only.",
        )

    if client is not None:
        openai_client = client
    else:
        client_kwargs: dict[str, Any] = {"api_key": config.api_key}
        if config.base_url.strip():
            client_kwargs["base_url"] = config.base_url.strip()
        openai_client = OpenAI(**client_kwargs)

    messages = _build_messages(
        file_path=file_path,
        source=source,
        ast_findings=ast_findings,
        ruleset=ruleset,
        max_source_chars=config.max_source_chars,
    )

    try:
        parsed = _request_structured_payload(
            openai_client,
            config=config,
            messages=messages,
        )
    except Exception as exc:
        safe_reason = sanitize_error_message(exc, config.api_key)
        logger.warning("OpenAI review failed for %s: %s", file_path, safe_reason)
        return AIReviewResult(
            findings=baseline,
            ai_warning=f"AI review unavailable ({safe_reason}); deterministic AST findings preserved.",
        )

    return _validate_and_merge(
        file_path=file_path,
        source=source,
        ast_findings=ast_findings,
        payload=parsed,
        allowed_file_paths=allowed,
        max_ai_findings=config.max_ai_findings_per_file,
    )
