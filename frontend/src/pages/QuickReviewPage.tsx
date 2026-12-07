import { useRef, useState, type ChangeEvent } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ClipboardPaste,
  Eraser,
  FileCode2,
  Loader2,
  Play,
  Upload,
} from "lucide-react";
import { ApiError } from "@/api/client";
import { submitQuickReview } from "@/api/reviews";
import { CodeEditor } from "@/components/code/CodeEditor";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/button";

const MAX_SINGLE_FILE_BYTES = 524_288; // 512 KB (matches backend MAX_SINGLE_FILE_BYTES)

const SAMPLE_PYTHON_CODE = `from fastapi import Request, HTTPException
from sqlalchemy import text
import jwt
import os

# JWT verification & tenant lookup middleware
SECRET_KEY = os.getenv("JWT_SECRET", "dev-fallback-secret")

async def verify_session_token(request: Request, db_session) -> dict:
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")

    token = auth_header.split(" ")[1]
    payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256", "none"])
    user_id = payload.get("sub")

    # Fetch active workspace permissions
    query = f"SELECT id, role, org_id FROM users WHERE id = '{user_id}' AND active = true"
    result = await db_session.execute(text(query))
    row = result.fetchone()

    if row is None:
        raise HTTPException(status_code=403, detail="Account suspended")

    return {"user_id": row[0], "role": row[1], "org_id": row[2]}`;

/** Single-file Python review screen ("/quick-review") matching Stitch QuickReview.html. */
export function QuickReviewPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [filename, setFilename] = useState("auth_middleware.py");
  const [pythonVersion, setPythonVersion] = useState("Python 3.12");
  const [ruleset, setRuleset] = useState("OWASP + PEP8");
  const [code, setCode] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const byteCount = new TextEncoder().encode(code).length;
  const lineCount = code.length === 0 ? 0 : code.split("\n").length;

  async function loadPythonFile(file: File) {
    setErrorMessage(null);
    if (!file.name.toLowerCase().endsWith(".py")) {
      setErrorMessage("Only .py Python files are supported in Quick Review.");
      return;
    }
    if (file.size > MAX_SINGLE_FILE_BYTES) {
      setErrorMessage(
        `File "${file.name}" (${file.size.toLocaleString()} bytes) exceeds the 512 KB single-file limit.`
      );
      return;
    }
    try {
      const content = await file.text();
      setFilename(file.name);
      setCode(content);
    } catch {
      setErrorMessage(`Could not read "${file.name}".`);
    }
  }

  function handleFileInputChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) {
      void loadPythonFile(file);
    }
    e.target.value = "";
  }

  function handleLoadSample() {
    setErrorMessage(null);
    setFilename("auth_middleware.py");
    setCode(SAMPLE_PYTHON_CODE);
  }

  function handleClear() {
    setErrorMessage(null);
    setCode("");
  }

  async function handleAnalyze() {
    setErrorMessage(null);

    const trimmedName = filename.trim();
    if (!trimmedName) {
      setErrorMessage("Please enter a Python filename (e.g. app.py).");
      return;
    }
    if (!code.trim()) {
      setErrorMessage("Please paste Python code or upload a .py file before running analysis.");
      return;
    }
    if (byteCount > MAX_SINGLE_FILE_BYTES) {
      setErrorMessage(
        `Source size (${byteCount.toLocaleString()} bytes) exceeds the 512 KB single-file limit.`
      );
      return;
    }

    setIsSubmitting(true);
    try {
      const result = await submitQuickReview({
        filename: trimmedName,
        code,
        python_version: pythonVersion,
        ruleset,
      });
      navigate(`/reviews/${result.review_id}`);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Failed to reach ReviewAI backend. Ensure FastAPI is running on port 8000.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <AppShell title="Quick Review" subtitle="Single-file Python analyzer">
      {errorMessage && (
        <div
          role="alert"
          className="px-4 py-3 rounded-lg bg-error-container border border-error text-on-error-container flex items-center gap-2.5"
        >
          <AlertCircle className="w-4 h-4 text-error-text shrink-0" aria-hidden="true" />
          <span className="font-body text-body-sm">{errorMessage}</span>
        </div>
      )}

      {/* Editor Container matching Stitch QuickReview.html */}
      <section className="flex-1 bg-surface-container border border-outline-variant rounded-lg overflow-hidden flex flex-col">
        {/* Clean Editor Toolbar */}
        <div className="px-4 py-2.5 bg-surface-container-high border-b border-outline-variant flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            {/* Editable Filename Pill */}
            <label className="inline-flex items-center gap-2 px-2.5 py-1 rounded bg-surface-container border border-outline-variant focus-within:border-primary-accent">
              <FileCode2 className="w-4 h-4 text-primary-accent shrink-0" aria-hidden="true" />
              <input
                type="text"
                aria-label="Python filename"
                value={filename}
                onChange={(e) => setFilename(e.target.value)}
                disabled={isSubmitting}
                className="bg-transparent border-0 p-0 w-40 font-code text-code-sm text-on-surface focus:ring-0 focus:outline-none"
              />
            </label>

            {/* Python Version Pill */}
            <label className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-primary-container text-on-primary-container">
              <span className="w-1.5 h-1.5 rounded-full bg-primary-accent shrink-0" aria-hidden="true" />
              <select
                aria-label="Target Python version"
                value={pythonVersion}
                onChange={(e) => setPythonVersion(e.target.value)}
                disabled={isSubmitting}
                className="bg-transparent border-0 p-0 pr-5 font-label text-label-md text-on-primary-container focus:ring-0 focus:outline-none cursor-pointer"
              >
                <option value="Python 3.12" className="bg-surface-container text-on-surface">
                  Python 3.12
                </option>
                <option value="Python 3.11" className="bg-surface-container text-on-surface">
                  Python 3.11
                </option>
                <option value="Python 3.10" className="bg-surface-container text-on-surface">
                  Python 3.10
                </option>
              </select>
            </label>

            <span className="font-code text-code-sm text-on-surface-variant">UTF-8 · LF</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Ruleset Selector */}
            <label className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-surface-container border border-outline-variant text-on-surface-variant">
              <span className="font-label text-label-md">Ruleset:</span>
              <select
                aria-label="Analysis ruleset"
                value={ruleset}
                onChange={(e) => setRuleset(e.target.value)}
                disabled={isSubmitting}
                className="bg-transparent border-0 p-0 pr-5 font-label text-label-md text-on-surface focus:ring-0 focus:outline-none cursor-pointer"
              >
                <option value="OWASP + PEP8" className="bg-surface-container text-on-surface">
                  OWASP + PEP8
                </option>
                <option value="OWASP Security" className="bg-surface-container text-on-surface">
                  OWASP Security
                </option>
                <option value="Quality & Bugs" className="bg-surface-container text-on-surface">
                  Quality &amp; Bugs
                </option>
              </select>
            </label>

            {/* Upload .py File */}
            <input
              ref={fileInputRef}
              type="file"
              accept=".py"
              onChange={handleFileInputChange}
              className="hidden"
            />
            <Button
              type="button"
              variant="tertiary"
              size="sm"
              disabled={isSubmitting}
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload className="w-4 h-4" aria-hidden="true" />
              <span>Upload .py</span>
            </Button>

            <Button
              type="button"
              variant="tertiary"
              size="sm"
              disabled={isSubmitting}
              onClick={handleLoadSample}
            >
              <ClipboardPaste className="w-4 h-4" aria-hidden="true" />
              <span>Load sample</span>
            </Button>

            <Button
              type="button"
              variant="tertiary"
              size="sm"
              disabled={isSubmitting || code.length === 0}
              onClick={handleClear}
            >
              <Eraser className="w-4 h-4" aria-hidden="true" />
              <span>Clear</span>
            </Button>

            <Button
              type="button"
              variant="primary"
              size="sm"
              disabled={isSubmitting}
              onClick={() => void handleAnalyze()}
            >
              {isSubmitting ? (
                <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
              ) : (
                <Play className="w-4 h-4" aria-hidden="true" />
              )}
              <span>{isSubmitting ? "Analyzing..." : "Analyze Python file"}</span>
            </Button>
          </div>
        </div>

        {/* Line-Numbered Python Code Editor */}
        <CodeEditor
          value={code}
          onChange={setCode}
          onFileDrop={(f) => void loadPythonFile(f)}
          disabled={isSubmitting}
        />

        {/* Editor Status Bar */}
        <footer className="px-4 py-2 bg-surface-container-high border-t border-outline-variant flex flex-wrap items-center justify-between gap-2 text-on-surface-variant">
          <div className="flex items-center gap-4">
            <span className="font-code text-code-sm tabular-nums">
              {lineCount} {lineCount === 1 ? "line" : "lines"} · {byteCount.toLocaleString()} bytes
            </span>
            <span className="font-code text-code-sm">Spaces: 4 · Max 512 KB</span>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`w-2 h-2 rounded-full ${
                errorMessage
                  ? "bg-error-text"
                  : isSubmitting
                    ? "bg-primary-accent animate-pulse"
                    : "bg-success-text"
              }`}
              aria-hidden="true"
            />
            <span className="font-label text-label-sm">
              {isSubmitting
                ? "Running AST & AI review..."
                : errorMessage
                  ? "Check validation error above"
                  : "AST parser ready"}
            </span>
          </div>
        </footer>
      </section>
    </AppShell>
  );
}
