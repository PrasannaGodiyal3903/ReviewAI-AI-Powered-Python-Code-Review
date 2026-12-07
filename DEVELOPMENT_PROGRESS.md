# ReviewAI — Development Progress

## Current Status: All Milestones Complete (1–6F) — Project Finished

Last updated: 2026-12-07

---

## Environment Updates
- **Python 3.12 Migration:** Switched `backend/.venv` from Python 3.15.2 to **Python 3.12.10** so all 14 backend dependencies (`fastapi`, `uvicorn`, `sqlalchemy`, `psycopg[binary]`, `alembic`, `pydantic`, `pydantic-core`, `pydantic-settings`, `python-dotenv`, `python-multipart`, `openai`, `pytest`, `httpx`) run on an officially supported Python version.
- **Live PostgreSQL 19 Verified:** Created the `reviewai` database, fixed `%`-escaping in `backend/alembic/env.py` for URL-encoded passwords in `DATABASE_URL`, applied `alembic upgrade head` (`0001_initial_schema`), verified all tables/constraints (`reviews`, `review_files`, `findings`, `fk_findings_file_same_review`), and verified live `GET /api/health` returns `200 OK` (`{"status":"ok","database":"connected"}`).

---

## Completed in Milestone 1 (Project & Design Foundation)

### Frontend (`frontend/`)
- Initialized React 18 + TypeScript + Vite project with Tailwind CSS v3 + `shadcn/ui` primitives matching `designs/DESIGN.md` tokens.
- Built reusable `AppShell` and `SidebarNav` matching the Stitch workspace layout (`w-60` left sidebar + top bar + `max-w-[1440px]` content area).
- Wired all 7 frontend routes (`/`, `/dashboard`, `/quick-review`, `/project-review`, `/reviews`, `/reviews/:reviewId`, `/reviews/:reviewId/findings/:findingId`, `/history`).
- Verified `npm run build` (`tsc -b && vite build`) passes cleanly (left untouched during Milestone 2).

### Backend (`backend/`)
- Configured FastAPI app, `Settings` (`app/core/config.py`), auth-ready stub (`app/core/deps.py`), PostgreSQL SQLAlchemy models (`Review`, `ReviewFile`, `Finding` with `uq_review_files_id_review_id` and composite FK `fk_findings_file_same_review`), Alembic migration (`0001_initial_schema.py`), `GET /api/health`, and `lifespan` recovery for interrupted `BackgroundTasks`.

---

## Completed in Milestone 2 (AST Analysis, ZIP Security & Health Score)

All Milestone 2 modules live in `backend/app/services/` and are **100% independent of FastAPI, SQLAlchemy, PostgreSQL, and OpenAI**:

- **`backend/app/services/ast_analyzer.py`:**
  - Pure `ast.parse()` + depth- and node-bounded `ast.NodeVisitor` (never imports or executes user code).
  - Enforces configurable limits: `max_file_bytes` (512 KB), `max_lines` (15,000), `max_ast_depth` (200), `max_ast_nodes` (100,000), and catches `SyntaxError`, `RecursionError`, `MemoryError`, and `ValueError` from `ast.parse()`.
  - Implements 11 deterministic rules (`SEC-001`..`SEC-005`, `BUG-001`..`BUG-003`, `PERF-001`, `QUAL-001`, `QUAL-002`).
  - `SEC-001` tracks single-scope local variable assignments (e.g., `query = f"..."` / `query += ...` passed to `.execute()` / `text()`); full cross-file/inter-procedural taint tracking is out of scope and explicitly documented.
  - Risky API findings (`eval`, `exec`, `pickle.loads`, `yaml.load`, `subprocess(..., shell=True)`) explicitly note they flag risky patterns rather than automatic proof of exploitability.
- **`backend/app/services/zip_processor.py`:**
  - Enforces unified `50 MB` compressed upload limit, `200 MB` uncompressed ZIP-bomb stream limit, `2,000` max archive entries, `1,000` max `.py` files, `512 KB` per-file cap, and `20 MB` total source cap.
  - Validates archive paths against Zip-Slip (`..`), null bytes, POSIX absolute paths, backslashes, Windows drive letters (`C:\`), symlinks (`stat.S_ISLNK`), and verified `Path.resolve().is_relative_to(extract_root)`.
  - Excludes `.venv`, `venv`, `__pycache__`, `.git`, `node_modules`, etc., reads `pyproject.toml` safely as text to detect Python version hints, computes SHA-256, and deletes temporary extraction directories on exit.
- **`backend/app/services/scoring.py`:**
  - Implements deterministic, configurable `calculate_health_score()` (`raw_penalty / max(1.0, sqrt(files_analyzed))`) with default weights `15 / 7 / 3 / 1` and explicit disclaimer that it is a ReviewAI-specific heuristic metric (not CVSS).
- **Fixtures & Tests (`backend/tests/`):**
  - Added sample fixtures (`vulnerable_app.py`, `clean_app.py`, `syntax_error.py`).
  - Added `test_ast_analyzer.py`, `test_zip_processor.py`, and `test_scoring.py` covering all rules, local-variable SQL tracking, limits, non-execution, malicious ZIPs, and scoring math.

---

## Configuration & Run Commands

### Backend
```powershell
cd "c:\Users\Prasanna Godiyal\Desktop\ReviewAI\backend"
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
Run migrations (once PostgreSQL is installed and running):
```powershell
cd "c:\Users\Prasanna Godiyal\Desktop\ReviewAI\backend"
.\.venv\Scripts\alembic.exe upgrade head
```
Run complete backend test suite:
```powershell
cd "c:\Users\Prasanna Godiyal\Desktop\ReviewAI\backend"
.\.venv\Scripts\pytest.exe -v
```

### Frontend
```powershell
cd "c:\Users\Prasanna Godiyal\Desktop\ReviewAI\frontend"
npm run dev
```

---

## Unresolved Environment Setup / Notes
- None for Milestone 1 & Milestone 2 (`OPENAI_API_KEY` will be required when implementing and testing live OpenAI calls in Milestone 3).

---

## Completed in Milestone 3A (OpenAI Integration & Strict Validation)
- Implemented `backend/app/services/ai_reviewer.py`:
  - Uses Pydantic structured outputs (`AIFileReviewPayload`) via OpenAI `chat.completions.parse` with configurable model, timeout, and source prompt limits (`AIReviewerConfig`).
  - Validates every AI finding against allowed file paths, 1-indexed file line boundaries (`1 <= line_start <= line_end <= total_lines`), allowed severities (`critical`, `high`, `medium`, `low`), allowed categories (`security`, `bug`, `performance`, `quality`), `0..100` confidence, and required non-empty fields.
  - Always slices `code_snippet` directly from the original Python source (`extract_snippet`); never trusts AI-supplied snippets, and validates `suggested_code` identifier relevance against the source file.
  - Preserves all deterministic AST findings if `OPENAI_API_KEY` is unconfigured, OpenAI times out/errors, or structured output fails, recording a redacted `ai_warning` (`sanitize_error_message`) without ever exposing API keys.
- Added `backend/tests/test_ai_reviewer.py` (5 unit tests covering OpenAI JSON schema generation, enrichment + valid AI findings, invalid path/line/enum/empty-field rejection, unrelated patch stripping, AST preservation, and secret redaction).

---

## Completed in Milestone 3B, 3C & 3D (Pipeline, Review APIs, Dashboard & History)
- **3B — Review Pipeline (`backend/app/services/review_pipeline.py`):**
  - Connected `ast_analyzer`, `zip_processor`, `ai_reviewer`, and `scoring` to PostgreSQL via SQLAlchemy.
  - Implemented `run_quick_review()`, `run_zip_review_pipeline()` (run via FastAPI `BackgroundTasks` with guaranteed `temp_zip_path` cleanup in `finally:`), and `retry_existing_review_pipeline()`.
  - Verified `lifespan()` startup recovery marks interrupted `pending`/`processing` jobs as `failed` so they can be retried.
- **3C — Review & Finding APIs (`app/schemas/review.py`, `app/schemas/finding.py`, `app/api/reviews.py`, `app/api/findings.py`):**
  - `POST /api/reviews/quick` (`201 Created`, enforces `MAX_SINGLE_FILE_BYTES`)
  - `POST /api/reviews/project` (`202 Accepted`, streams `.zip`, enforces `50 MB` limit and ZIP signature, queues `BackgroundTasks`)
  - `GET /api/reviews/{review_id}/status` (live stage label, percentage, file progress)
  - `GET /api/reviews/{review_id}` (supports `severity`, `file_id`, `source` filters)
  - `GET /api/findings/{finding_id}` (authoritative snippet, AI explanation, suggested patch)
  - `POST /api/reviews/{review_id}/retry` (`202 Accepted` / `409` / `400`)
- **3D — Dashboard & History APIs (`app/schemas/dashboard.py`, `app/api/dashboard.py`, `app/api/reviews.py`):**
  - `GET /api/dashboard/summary` (SQL aggregations + 5 most recent reviews)
  - `GET /api/reviews` (search, `all|zip|quick` filter, and pagination)
- **Tests Added:**
  - `backend/tests/test_review_pipeline.py` (5 PostgreSQL integration tests including composite FK integrity check)
  - `backend/tests/test_api_endpoints.py` (6 end-to-end API tests covering 3C and 3D)

---

## Completed in Milestone 4A (Quick Review UI)
- Added `frontend/src/types/review.ts` with TypeScript interfaces aligned strictly with FastAPI Pydantic schemas.
- Extended `frontend/src/api/client.ts` (`apiRequest`, `ApiError`) and created `frontend/src/api/reviews.ts` (`submitQuickReview`).
- Built `frontend/src/components/code/CodeEditor.tsx` (synchronized line-number gutter, 4-space Tab indentation, drag-and-drop `.py` file support).
- Implemented `frontend/src/pages/QuickReviewPage.tsx` matching `designs/screens/quick-review/QuickReview.html`:
  - Supports pasting/editing Python code, uploading `.py` files (with 512 KB validation), loading sample code, clearing, choosing Python version/ruleset, inline validation & API error banners, loading indicator, and navigating to `/reviews/:reviewId` on completion.

---

## Completed in Milestone 4B (Full Project Review UI)
- Extended `frontend/src/api/reviews.ts` with `uploadProjectZip` (`XMLHttpRequest` with real upload progress events and FastAPI error parsing), `fetchReviewStatus` (`AbortSignal`-aware polling), and `retryReview`.
- Implemented `frontend/src/pages/ProjectReviewPage.tsx` matching `designs/screens/full-project-review/FullProjectReview.html`:
  - Drag-and-drop and file-picker `.zip` selection enforcing the unified **50 MB** upload limit with selected filename, formatted size, project name, and ruleset inputs.
  - Real upload progress bar (`0-100%`) followed by live 1-second polling of `GET /api/reviews/{review_id}/status` showing stage (`1. AST Parsing & Structure`, `2. Security Analysis`, `3. Fix Synthesis`), progress percentage, active file path, file counts, LOC, detected Python version, and excluded count.
  - Automatically stops polling and navigates to `/reviews/:reviewId` upon completion; stops polling on failure and offers conditional `Retry analysis` only when extracted files were stored (`files_total > 0`), or `Select another ZIP` otherwise.
  - Cleans up intervals and aborts in-flight requests on unmount/navigation.

---

## Completed in Milestone 4C (Project Analysis Results UI)
- Extended `frontend/src/api/reviews.ts` with `fetchReviewDetail(reviewId, filters, signal)` supporting `?severity=`, `?file_id=`, and `?source=` query parameters.
- Created `frontend/src/components/reviews/ReviewBadges.tsx` (`SeverityBadge`, `FindingSourceBadge`, `ReviewStatusBadge`) and `frontend/src/components/reviews/FileTree.tsx` (hierarchical directory/file explorer with finding count badges and skipped-file indicators).
- Implemented `frontend/src/pages/AnalysisResultsPage.tsx` matching `designs/screens/project-analysis-results/ProjectAnalysisResults.html`:
  - Displays actual `health_score` (with explicit heuristic disclaimer), status badge, files analyzed, LOC, severity summary cards, `ai_warning` banner, and skipped/parse-error file notices.
  - Implements live API filtering by severity, file ID, and source (`Static AST`, `AI Review`, `AST + AI`) with `Reset filters` and `AbortController` request cancellation.
  - Groups findings by `file_path` with Rule ID, Title, Severity, Category, Source badge, line numbers, summary, and links to `/reviews/:reviewId/findings/:findingId`.
  - Handles missing `:reviewId` (`/reviews`), loading, `404`/`422`/API errors, failed/processing reviews, and empty findings cleanly.

---

## Completed in Milestone 4D (Finding Details UI)
- Created `frontend/src/api/findings.ts` (`fetchFindingDetail`) calling `GET /api/findings/{finding_id}` with `AbortSignal`.
- Added Stitch Python syntax-highlight token classes (`.tok-kw`, `.tok-fn`, `.tok-str`, `.tok-cm`, `.tok-type`) to `frontend/src/index.css` and built `frontend/src/components/code/CodeViewer.tsx` (line-numbered, XSS-safe React tokenizer with flagged-line highlighting).
- Added optional `headerLeft` prop to `frontend/src/components/layout/AppShell.tsx` to support the Stitch breadcrumb header (`← Analysis Results / Finding Details [RULE-ID]`).
- Implemented `frontend/src/pages/FindingDetailsPage.tsx` matching `designs/screens/finding-details/FindingDetails.html`:
  - Displays actual finding title, Rule ID, Severity, Category, Source (`Static AST`, `AI Review`, `AST + AI`), optional CWE ID, Confidence, file path, line range, flagged original source snippet, `Why it fails`, `Production impact`, and `Remediation guidance`.
  - Conditionally renders the `Suggested correction` code block and `Copy suggested patch` action only when `suggested_code` is returned, clearly marked `Suggested fix (not auto-applied)`.
  - Handles loading, `404` missing finding, `422` invalid finding ID, API error states, and navigation back to `/reviews/:reviewId`.

---

## Completed in Milestone 5A (Dashboard UI)
- Extended `frontend/src/api/reviews.ts` with `fetchDashboardSummary(signal)` calling `GET /api/dashboard/summary`.
- Created `frontend/src/lib/formatters.ts` (`formatReviewDate`, `getLeadFindingBadge`) for shared formatting across Dashboard and History.
- Implemented `frontend/src/pages/DashboardPage.tsx` matching `designs/screens/dashboard/Dashboard.html`:
  - Displays live KPIs (`total_reviews`, `total_files_analyzed`, `total_loc_scanned`, `total_issues_detected`, `critical` count), stacked proportional severity distribution bar + breakdown cards (`Critical`, `High`, `Medium`, `Low`), Quick/ZIP action cards, and `Recent reviews` table linking each row to `/reviews/:reviewId`.
  - Handles loading, empty (`No reviews yet`), and API error states with retry without inventing fake metrics.

---

## Completed in Milestone 5B & 5C (Review History & Landing Page)
- **5B — Review History (`frontend/src/pages/ReviewHistoryPage.tsx`):**
  - Extended `frontend/src/api/reviews.ts` with `fetchReviewHistory()` calling `GET /api/reviews`.
  - Implemented debounced search, review type filters (`All runs`, `Project ZIP`, `Quick file`), and server-driven pagination (`Previous` / `Next` with `page_size=10`).
  - Displays actual review date, project name/type, files analyzed, issue counts, health score, status badge, `Open` link to `/reviews/:reviewId`, and conditional `Retry` for failed runs with stored files.
  - Handles loading, empty/filtered-empty, and API error states.
- **5C — Landing Page (`frontend/src/pages/LandingPage.tsx`):**
  - Recreated the Stitch `LandingPageRedesign.html` visual identity (`.augment-canvas` backdrop, `.hero-headline`, 3-pane illustrative IDE preview, alternating capabilities section, 3-step workflow, final CTA, and footer) in `src/index.css` and `LandingPage.tsx`.
  - Added working navigation CTAs to `/quick-review`, `/project-review`, `/dashboard`, and `/history`.
  - Kept all claims strictly accurate to implemented behavior (zero-execution AST parsing, 50 MB safe ZIP ingestion, schema-validated AI explanations, manual patch copying—no fake stats, testimonials, or unimplemented taint claims).

---

## Completed in Milestone 6A (Full Application Regression Testing)
- Audited all TypeScript interfaces (`frontend/src/types/review.ts`) against FastAPI Pydantic response schemas (`QuickReviewResponse`, `ProjectReviewAcceptedResponse`, `ReviewStatusResponse`, `ReviewDetailResponse`, `FindingDetailResponse`, `ReviewHistoryResponse`, `DashboardSummaryResponse`, `RetryReviewResponse`).
- Fixed 3 genuine bugs discovered during audit:
  1. `backend/app/services/review_pipeline.py`: Quick reviews with `SyntaxError` / `parse_error` now record `health_score = None` instead of a misleading `100`.
  2. `frontend/src/pages/AnalysisResultsPage.tsx`: Cleared stale review state synchronously when switching between review IDs (`review?.id === reviewId`).
  3. `frontend/src/pages/ReviewHistoryPage.tsx`: Added automatic 1.5s polling when any visible row is `pending` or `processing` (e.g., after clicking `Retry`).
- Added regression test `test_syntax_error_quick_review_has_null_health_score_and_combined_filters` in `backend/tests/test_api_endpoints.py`.
- Verified complete backend suite (`pytest -v`: **48 passed**), frontend production build (`tsc -b && vite build`: **passed**), and live 7-route + end-to-end Vite/FastAPI/PostgreSQL regression checks.

---

## Completed in Milestone 6B (Live AI Provider Integration & Fallback Verification)
- Added OpenAI-compatible `OPENAI_BASE_URL` configuration (`backend/app/core/config.py`, `backend/app/services/review_pipeline.py`, `backend/.env.example`) and JSON fallback + `Bearer` token redaction in `backend/app/services/ai_reviewer.py` while keeping `OpenAI` SDK Chat Completions, local `AIFileReviewPayload` Pydantic validation, source-sliced `code_snippet`, and AST fallback intact.
- Verified live Gemini Developer API integration through Google AI Studio's OpenAI-compatible endpoint (`https://generativelanguage.googleapis.com/v1beta/openai/`) with `gemini-3.5-flash-lite` (after `gemini-3.8-flash` returned HTTP 503 high demand during preflight):
  - Confirmed `chat.completions.parse(..., response_format=AIFileReviewPayload)` produces schema-valid `AIFileReviewPayload` responses.
  - Verified live Quick Review (`auth_middleware.py`): completed (`health_score=70`, `ai_warning=None`) with `SEC-005` and `SEC-001` enriched to `ast+ai` and rendered in Finding Details with suggested fixes.
  - Verified live ZIP Project Review (4 `.py` files): completed (`health_score=82`, `ai_warning=None`) with `ast+ai` (`SEC-001`, `SEC-005`) plus AI-discovered `PY-ZERO-DIVISION` (`source="ai"`) on `src/utils/math_ops.py` with original source snippet and suggested fix.
  - Verified `MAX_AI_FILES_PER_ZIP=2` prioritization against a 4-file ZIP: top-2 prioritized files received `ast+ai`, unprioritized `c_small_vuln.py` preserved deterministic `ast`, and `d_clean.py` stayed empty.
- Added fallback & compatibility tests in `backend/tests/test_ai_reviewer.py` (`test_openai_timeout_ratelimit_unavailable_and_malformed_preserve_ast`, `test_pipeline_completes_with_ast_and_warning_when_openai_fails`, `test_json_fallback_when_provider_rejects_json_schema_and_preserves_validation`) and kept offline API tests isolated in `backend/tests/test_api_endpoints.py`.

---

## Completed in Milestone 6C (Security & Edge-Case Review)
- Audited FastAPI routes, ZIP ingestion, AST parsing, AI redaction, and React rendering for security and edge-case gaps:
  - Escaped SQL `ILIKE` wildcards (`\`, `%`, `_`) in `GET /api/reviews` (`backend/app/api/reviews.py`).
  - Cleared `ai_warning` and `completed_at` on `POST /api/reviews/{review_id}/retry` (`backend/app/api/reviews.py`).
  - Rejected null bytes and `"."` / `".."` filenames in `QuickReviewRequest.normalize_filename` (`backend/app/schemas/review.py`).
  - Extended `_API_KEY_RE` in `backend/app/services/ai_reviewer.py` to also redact Google AI Studio `AIza...` keys.
  - Added regression test `test_security_edge_cases_ilike_null_filename_and_invalid_uuids` (`backend/tests/test_api_endpoints.py`) and Gemini redaction assertion (`backend/tests/test_ai_reviewer.py`).

---

## Completed in Milestone 6D (`README.md` & Architecture Documentation)
- Created comprehensive [`README.md`](README.md) documenting the system architecture, all 7 React routes, 11 deterministic AST rules, AI validation & fallback guarantees, heuristic 0–100 health score formula, security controls, local setup, API reference, and test commands.

---

## Completed in Milestone 6E (Demo Sample Project & End-to-End Test)
- Created realistic sample Python project under `samples/demo-python-project/` (`pyproject.toml`, `app/db/repository.py`, `app/auth/tokens.py`, `app/integrations/runner.py`, `app/services/metrics.py`, clean `app/utils/text_format.py`) and packaged `samples/demo-python-project.zip`.
- Verified complete live E2E flow (`Landing` -> `Project Review` -> `Analysis Results` -> `Finding Details` -> `Dashboard` -> `Review History`) against FastAPI, PostgreSQL 19, and Gemini (`gemini-3.5-flash-lite`): `5` Python files (`56 LOC`), `11` findings (`10 AST + AI`, `1 AI Review` `PY-ZERODIVISION`), `health_score=58/100`, `ai_warning=None`, severity & source filters verified.

---

## Completed in Milestone 6F (Recruiter Demonstration Walkthrough & Final Sign-off)
- Created [`DEMO_WALKTHROUGH.md`](DEMO_WALKTHROUGH.md) with a step-by-step live demo script and verified talking points.
- Cleaned up temporary verification DB records and verified the complete backend test suite (`52 passed`) and frontend production build (`tsc -b && vite build`).

---

## Remaining Work
- None. All planned milestones (1–6F) are complete and verified.
