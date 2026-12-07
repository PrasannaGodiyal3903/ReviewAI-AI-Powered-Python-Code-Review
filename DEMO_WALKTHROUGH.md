# ReviewAI — Recruiter Demonstration Walkthrough

This 3-minute walkthrough demonstrates **ReviewAI** end-to-end across static AST analysis, secure `.zip` ingestion, schema-validated AI enrichment, PostgreSQL persistence, and interactive triage.

---

## 1. Pre-Demo Startup (~30 seconds)
Start the backend API and Vite frontend in two terminals:

```powershell
# Terminal 1 — FastAPI Backend
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — React + TypeScript Frontend
cd frontend
npm run dev
```

Open `http://localhost:5173/`.

---

## 2. Landing & Architecture Narrative (`/` -> `/quick-review`)
1. On the Landing Page (`/`), highlight the two-pass analysis design:
   - **Pass 1 (Deterministic AST)**: Parses Python via `ast` without ever executing or importing uploaded code.
   - **Pass 2 (Schema-Validated AI)**: Enriches AST findings and adds semantic checks via Pydantic structured outputs (`AIFileReviewPayload`), always slicing `code_snippet` from the original file and falling back safely to AST if the provider errors or times out.
2. Click **Quick Review** (`/quick-review`), click **Load sample**, and click **Analyze Python file** (`auth_middleware.py`).
   - Show immediate `SEC-005` (`JWT decode accepts insecure "none" algorithm`) and `SEC-001` (`SQL injection`) findings enriched as **`AST + AI`**, plus the `70 / 100` heuristic score.

---

## 3. Full Project ZIP Review (`/project-review`)
1. Navigate to **Project Review** (`/project-review`).
2. Upload [`samples/demo-python-project.zip`](samples/demo-python-project.zip) (`5` Python files, `56 LOC`, `pyproject.toml` specifying Python `>=3.12`).
3. Click **Analyze ZIP archive** to trigger `POST /api/reviews/project` (`202 Accepted`) and live `/status` polling.

### Verified Findings on `demo-python-project.zip`
When processing completes, ReviewAI navigates to `/reviews/:reviewId` with:
- **Health Score**: `58 / 100` (`Heuristic score (not CVSS) · OWASP + PEP8 · Python (>=3.12)`)
- **Files Analyzed**: `5 Python files` (`4 with findings`, `56 LOC`)
- **Detected Issues (`11` total — `4` Critical, `4` High, `2` Medium, `1` Low)**:
  - `app/db/repository.py` (`3`): `SEC-001` SQL injection (`Critical`), `PERF-001` DB call in loop (`High`), `QUAL-002` unused import (`Low`) — all `AST + AI`
  - `app/auth/tokens.py` (`2`): `SEC-005` JWT `algorithms=["none"]` (`Critical`), `SEC-004` hardcoded signing secret (`High`) — `AST + AI`
  - `app/integrations/runner.py` (`3`): `SEC-002` `subprocess.run(..., shell=True)` (`Critical`), `SEC-003` unsafe `yaml.load()` (`Critical`), `BUG-002` silent `except Exception: pass` (`Medium`) — `AST + AI`
  - `app/services/metrics.py` (`3`): `BUG-001` mutable default list (`High`), `BUG-003` `== None` (`Medium`) as `AST + AI`, plus AI-discovered `PY-ZERODIVISION` (`High`) on `compute_error_rate` as **`AI Review`**
  - `app/utils/text_format.py` (`0`): Clean module with zero findings

---

## 4. Interactive Triage & Patch Inspection
1. Filter by **Critical** (`4` findings) or by **AI Review** (`1` finding) in the toolbar on `/reviews/:reviewId`, then clear filters back to all `11`.
2. Click **`SEC-001`** (`Potential SQL injection via dynamically constructed query`) to open **Finding Details** (`/reviews/:reviewId/findings/:findingId`):
   - Point out the **`CWE-89`** badge, authoritative source-sliced snippet (`Line 8 flagged`), **Why it fails / Production impact / Remediation guidance**, and **Suggested fix (not auto-applied)** showing bound SQLAlchemy parameters.
3. Click **Analysis Results** to return to the review.

---

## 5. Workspace Visibility (`/dashboard` & `/history`)
1. Open **Dashboard** (`/dashboard`) to show live PostgreSQL SQL aggregations (total reviews, files scanned, LOC, severity breakdown, and `Recent reviews`).
2. Open **Review History** (`/history`) and search `demo-python-project` to show server-side wildcard-safe search, review type filtering, and pagination.

---

## 6. Key Engineering Highlights to Mention
- **Security by construction**: Zero execution of untrusted code; ZIP streaming enforces `50 MB` compressed and `200 MB` uncompressed caps, symlink blocking, and POSIX/Windows Zip-Slip prevention; API keys stay backend-only and are redacted from errors/logs.
- **No fabricated AI trust**: Every AI finding must match valid file paths, real line bounds, and enum schemas, while code snippets are sliced from original files and patch code is checked for identifier relevance.
- **Resilient degradation**: Removing or breaking the AI key/endpoint leaves all deterministic AST findings intact with an explicit `ai_warning` banner.
