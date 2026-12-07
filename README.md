# ReviewAI — AI-Powered Python Code Review Platform

ReviewAI is a full-stack Python static analysis and AI code review platform built with **FastAPI**, **SQLAlchemy 2 / PostgreSQL**, **Python `ast`**, **OpenAI-compatible Structured Outputs**, and **React + TypeScript + Tailwind CSS**.

It inspects both single Python files (**Quick Review**) and multi-file `.zip` repositories (**Full Project Review**), combining zero-execution deterministic AST analysis with schema-validated AI enrichment and remediation guidance.

---

## Screenshots

### Landing Page
| Hero & Workspace Preview | Static AST & AI Capabilities |
| :---: | :---: |
| ![Landing Hero](docs/screenshots/01-landing-hero.jpg) | ![Landing Features](docs/screenshots/02-landing-features.png) |

| Safe ZIP Ingestion & Workflow | Call to Action & Footer |
| :---: | :---: |
| ![Landing Workflow](docs/screenshots/03-landing-workflow.png) | ![Landing CTA](docs/screenshots/04-landing-cta.png) |

### Application Workspace
| Dashboard Overview | Quick Review (Single-File Analyzer) |
| :---: | :---: |
| ![Dashboard](docs/screenshots/05-dashboard.png) | ![Quick Review](docs/screenshots/06-quick-review.png) |

| Full Project ZIP Upload | Project Analysis Results |
| :---: | :---: |
| ![Full Project Review](docs/screenshots/07-project-review.png) | ![Project Analysis Results](docs/screenshots/08-analysis-results.png) |

| Review History |
| :---: |
| ![Review History](docs/screenshots/09-review-history.png) |

---

## Architecture Overview

```text
React + TypeScript (Vite)
  ├── /                          LandingPage
  ├── /dashboard                 DashboardPage          ──► GET /api/dashboard/summary
  ├── /quick-review              QuickReviewPage        ──► POST /api/reviews/quick
  ├── /project-review            ProjectReviewPage      ──► POST /api/reviews/project (+ /status polling)
  ├── /reviews/:reviewId         AnalysisResultsPage    ──► GET /api/reviews/{review_id} (+ retry)
  ├── /reviews/:reviewId/findings/:findingId
  │                              FindingDetailsPage     ──► GET /api/findings/{finding_id}
  └── /history                   ReviewHistoryPage      ──► GET /api/reviews
          │
          ▼
FastAPI Backend (backend/app)
  ├── zip_processor.py   Streams .zip safely, blocks Zip-Slip / symlinks / ZIP bombs
  ├── ast_analyzer.py    Parses Python AST safely (no exec/import), slices source snippets
  ├── ai_reviewer.py     Enriches AST findings & detects semantic issues via Pydantic schemas
  ├── scoring.py         Deterministic 0–100 heuristic health score
  └── review_pipeline.py Persists Review, ReviewFile, and Finding rows in PostgreSQL
```

---

## Implemented Capabilities

### 1. Deterministic Static AST Analyzer (`backend/app/services/ast_analyzer.py`)
Uploaded Python files are parsed using Python's built-in `ast` module and are **never executed or imported**.

| Rule ID | Category | Focus |
| :--- | :--- | :--- |
| `SEC-001` | `security` | Dynamic SQL query construction (`f-strings`, `+`, `%`, `.format()` with SQL keywords) |
| `SEC-002` | `security` | Risky shell command execution (`subprocess.*(..., shell=True)`, `os.system`, `os.popen`) |
| `SEC-003` | `security` | Dangerous execution / deserialization (`eval`, `exec`, `pickle.load(s)`, unsafe `yaml.load`) |
| `SEC-004` | `security` | Hardcoded secret literals assigned to credential-like variable names |
| `SEC-005` | `security` | Weak cryptography (`hashlib.md5`/`sha1`) and insecure JWT `algorithms=["none"]` / `verify_signature=False` |
| `BUG-001` | `bug` | Mutable default arguments (`list`, `dict`, `set`) in function definitions |
| `BUG-002` | `bug` | Bare `except:` or overly broad `except Exception: pass` swallowing errors |
| `BUG-003` | `bug` | Equality (`==` / `!=`) instead of identity (`is` / `is not`) for `None`, `True`, or `False` |
| `PERF-001` | `performance` | Potential N+1 I/O or database calls inside `for` / `while` loops |
| `QUAL-001` | `quality` | Long functions (>50 lines) and deep control-flow nesting (depth >= 4) |
| `QUAL-002` | `quality` | Unused module imports |

### 2. Schema-Validated AI Enrichment & AST Fallback (`backend/app/services/ai_reviewer.py`)
- Uses `OpenAI` Python SDK Chat Completions (`chat.completions.parse` with `AIFileReviewPayload`, with automatic JSON-mode fallback and strict `AIFileReviewPayload.model_validate_json` validation).
- Supports official OpenAI as well as OpenAI-compatible endpoints via `OPENAI_BASE_URL` (for example, Google's Gemini Developer API at `https://generativelanguage.googleapis.com/v1beta/openai/`).
- **Strict validation guards**:
  - Verifies AI findings reference an allowed `file_path` in the current review.
  - Verifies `1 <= line_start <= line_end <= total_lines`, valid `severity` (`critical`, `high`, `medium`, `low`), valid `category` (`security`, `bug`, `performance`, `quality`), `0 <= confidence <= 100`, and required fields.
  - **Authoritative snippets**: `code_snippet` is always sliced directly from the original Python source file (`extract_snippet`), never trusted from model output.
  - **Patch relevance check**: `suggested_code` is retained only if non-empty and referencing identifiers from the target file, and is never auto-applied.
  - **Graceful AST fallback**: If `OPENAI_API_KEY` is missing or the provider times out, rate-limits, is unavailable, or returns invalid output, all deterministic AST findings remain intact (`source="ast"`) and an `ai_warning` banner explains why AI enrichment was skipped.
  - **ZIP prioritization**: In multi-file `.zip` reviews, AST runs on all eligible `.py` files while AI calls prioritize files with AST findings and higher LOC up to `MAX_AI_FILES_PER_ZIP` (default `15`).

### 3. Heuristic Health Score (`backend/app/services/scoring.py`)
ReviewAI computes a deterministic `0–100` heuristic score for relative project comparison (**not** an industry-standard risk metric such as CVSS):

```text
raw_penalty  = 15 * critical + 7 * high + 3 * medium + 1 * low
file_divisor = max(1.0, sqrt(max(1, files_analyzed)))
health_score = clamp(round(100 - (raw_penalty / file_divisor)), 0, 100)
```

Files with `SyntaxError` / `parse_error` in a single-file Quick Review report `health_score = null` rather than a misleading `100`.

### 4. Security Controls
- **No Code Execution**: Uploaded source is parsed strictly with `ast.parse` and resource-capped (`MAX_SINGLE_FILE_BYTES`, `MAX_LINES_PER_FILE`, `MAX_AST_DEPTH`, `MAX_AST_NODES`).
- **ZIP Hardening (`zip_processor.py`)**: Enforces `50 MB` upload cap (`413` on overshoot), `200 MB` uncompressed ZIP-bomb streaming limit, `1000` `.py` file limit, symlink rejection, POSIX/Windows/drive-letter path traversal blocking, skips `.venv`/`__pycache__`/`.git`/`node_modules`/`dist`/`build`, and cleans up temporary archives in `finally:` blocks.
- **API & Secret Safety**: Keys are read only on the backend from `.env`, redacted from error messages/logs (`sanitize_error_message`), never stored in frontend code or API payloads, and history search escapes SQL `ILIKE` wildcards (`%`, `_`, `\`).

---

## Tech Stack
- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL (`psycopg[binary]`), Pydantic v2, `openai`, `pytest`, `httpx`
- **Frontend**: React 18, TypeScript, Vite 6, React Router 7, Tailwind CSS, `lucide-react`

---

## Setup & Running Locally

### Prerequisites
- Python **3.12+**
- Node.js **18+** & npm
- PostgreSQL running locally (tested with PostgreSQL 19)

### 1. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` with your PostgreSQL connection string and LLM provider configuration:

```env
DATABASE_URL=postgresql+psycopg://postgres:<password>@localhost:5432/reviewai
OPENAI_API_KEY=<your-api-key>
# Optional for OpenAI-compatible providers (e.g. Google AI Studio Gemini):
OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
OPENAI_MODEL=gemini-3.5-flash-lite
MAX_AI_FILES_PER_ZIP=15
```

Apply database migrations and start the API server:

```powershell
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify health: `GET http://127.0.0.1:8000/api/health` returns `{"status":"ok","database":"connected"}`.

### 2. Frontend Setup
```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`.

---

## API Reference

| Method & Path | Purpose |
| :--- | :--- |
| `GET /api/health` | Verifies API and PostgreSQL connectivity |
| `GET /api/dashboard/summary` | Workspace KPIs, severity distribution, and 5 most recent reviews |
| `GET /api/reviews` | Paginated, searchable (`search`), type-filterable (`all\|zip\|quick`) review history |
| `POST /api/reviews/quick` | Synchronous single-file Python AST + AI analysis (`201 Created`) |
| `POST /api/reviews/project` | Multi-file `.zip` upload (up to 50 MB) queued via `BackgroundTasks` (`202 Accepted`) |
| `GET /api/reviews/{review_id}/status` | Live ZIP analysis stage, progress percentage, and counters |
| `GET /api/reviews/{review_id}` | Full review detail, file summaries, and findings (`severity`, `file_id`, `source` filters) |
| `POST /api/reviews/{review_id}/retry` | Retries failed review when extracted source files exist in PostgreSQL (`202 Accepted`) |
| `GET /api/findings/{finding_id}` | Full finding explanation, authoritative code snippet, and manual suggested fix |

---

## Testing & Verification

### Backend Suite
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
Unit API tests automatically isolate `OPENAI_API_KEY` / `OPENAI_BASE_URL` so the offline suite runs deterministically without external API calls.

### Frontend Typecheck & Production Build
```powershell
cd frontend
npx tsc -b
npm run build
```

---

## Demo Project & Walkthrough
- Sample project archive: [`samples/demo-python-project.zip`](samples/demo-python-project.zip) (unpacked sources in [`samples/demo-python-project/`](samples/demo-python-project/))
- End-to-end demonstration guide: [`DEMO_WALKTHROUGH.md`](DEMO_WALKTHROUGH.md)
- Milestone history: [`DEVELOPMENT_PROGRESS.md`](DEVELOPMENT_PROGRESS.md)
