import { useEffect, useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  Circle,
  CloudUpload,
  FolderArchive,
  Loader2,
  Play,
  RotateCcw,
} from "lucide-react";
import { ApiError } from "@/api/client";
import { fetchReviewStatus, retryReview, uploadProjectZip } from "@/api/reviews";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { ProjectReviewAcceptedResponse, ReviewStatusResponse } from "@/types/review";

const MAX_ZIP_UPLOAD_BYTES = 50 * 1024 * 1024; // 50 MB (matches backend MAX_UPLOAD_MB=50)
const POLL_INTERVAL_MS = 1000;

const PIPELINE_STAGES = [
  { stage: 1, label: "1. AST Parsing & Structure" },
  { stage: 2, label: "2. Security Analysis" },
  { stage: 3, label: "3. Fix Synthesis" },
] as const;

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function truncateSha(sha: string): string {
  if (sha.length <= 12) return sha;
  return `${sha.slice(0, 6)}…${sha.slice(-6)}`;
}

/** ZIP project upload and live progress screen ("/project-review") matching FullProjectReview.html. */
export function ProjectReviewPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [projectName, setProjectName] = useState("");
  const [ruleset, setRuleset] = useState("OWASP + PEP8");

  const [isUploading, setIsUploading] = useState(false);
  const [uploadPercent, setUploadPercent] = useState(0);
  const [acceptedJob, setAcceptedJob] = useState<ProjectReviewAcceptedResponse | null>(null);
  const [statusData, setStatusData] = useState<ReviewStatusResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isRetrying, setIsRetrying] = useState(false);

  const activeReviewId = acceptedJob?.review_id ?? null;
  const currentStatus = statusData?.status ?? acceptedJob?.status ?? null;
  const isTerminal = currentStatus === "completed" || currentStatus === "failed";

  // Poll GET /api/reviews/{review_id}/status while pending/processing; clean up on unmount or completion.
  useEffect(() => {
    if (!activeReviewId || isTerminal) {
      return;
    }

    let cancelled = false;
    const abortController = new AbortController();

    async function pollOnce() {
      if (!activeReviewId || cancelled) return;
      try {
        const next = await fetchReviewStatus(activeReviewId, abortController.signal);
        if (cancelled) return;
        setStatusData(next);

        if (next.status === "completed") {
          navigate(`/reviews/${activeReviewId}`);
        } else if (next.status === "failed") {
          setErrorMessage(next.error_message || "ZIP project review failed.");
        }
      } catch (err) {
        if (cancelled || (err instanceof DOMException && err.name === "AbortError")) {
          return;
        }
        if (err instanceof ApiError) {
          setErrorMessage(err.message);
        } else {
          setErrorMessage("Lost connection while checking analysis status.");
        }
      }
    }

    void pollOnce();
    const timer = window.setInterval(() => {
      void pollOnce();
    }, POLL_INTERVAL_MS);

    return () => {
      cancelled = true;
      abortController.abort();
      window.clearInterval(timer);
    };
  }, [activeReviewId, isTerminal, navigate]);

  function selectZipFile(file: File) {
    setErrorMessage(null);
    setAcceptedJob(null);
    setStatusData(null);
    setUploadPercent(0);

    if (!file.name.toLowerCase().endsWith(".zip")) {
      setSelectedFile(null);
      setErrorMessage(`"${file.name}" is not a .zip archive. Please select a Python project .zip file.`);
      return;
    }
    if (file.size === 0) {
      setSelectedFile(null);
      setErrorMessage(`"${file.name}" is empty (0 bytes).`);
      return;
    }
    if (file.size > MAX_ZIP_UPLOAD_BYTES) {
      setSelectedFile(null);
      setErrorMessage(
        `"${file.name}" (${formatBytes(file.size)}) exceeds the 50 MB maximum upload limit.`
      );
      return;
    }

    setSelectedFile(file);
    setProjectName(file.name.replace(/\.zip$/i, ""));
  }

  function handleFileInputChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) {
      selectZipFile(file);
    }
    e.target.value = "";
  }

  function handleDrop(e: DragEvent<HTMLElement>) {
    e.preventDefault();
    setIsDragging(false);
    if (isUploading || (activeReviewId && !isTerminal)) return;
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) {
      selectZipFile(dropped);
    }
  }

  async function handleStartUpload() {
    if (!selectedFile) {
      setErrorMessage("Please select a .zip archive first.");
      return;
    }
    if (selectedFile.size > MAX_ZIP_UPLOAD_BYTES) {
      setErrorMessage("Archive exceeds the 50 MB maximum upload limit.");
      return;
    }

    setErrorMessage(null);
    setIsUploading(true);
    setUploadPercent(0);
    setStatusData(null);

    try {
      const accepted = await uploadProjectZip(selectedFile, {
        projectName,
        ruleset,
        onProgress: (pct) => setUploadPercent(pct),
      });
      setAcceptedJob(accepted);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Failed to upload archive to ReviewAI backend.");
      }
    } finally {
      setIsUploading(false);
    }
  }

  async function handleRetry() {
    if (!activeReviewId) return;
    setErrorMessage(null);
    setIsRetrying(true);
    try {
      await retryReview(activeReviewId);
      setStatusData((prev) =>
        prev
          ? { ...prev, status: "pending", error_message: null, progress_pct: 10 }
          : null
      );
      setAcceptedJob((prev) => (prev ? { ...prev, status: "pending" } : null));
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Failed to trigger retry.");
      }
    } finally {
      setIsRetrying(false);
    }
  }

  function handleResetSelection() {
    setSelectedFile(null);
    setProjectName("");
    setAcceptedJob(null);
    setStatusData(null);
    setUploadPercent(0);
    setErrorMessage(null);
  }

  const isBusy = isUploading || (activeReviewId !== null && !isTerminal);
  const canRetry =
    currentStatus === "failed" && (statusData?.files_total ?? 0) > 0 && activeReviewId !== null;
  const activeStage = statusData?.current_stage ?? 1;
  const progressPct = isUploading ? uploadPercent : (statusData?.progress_pct ?? 0);

  return (
    <AppShell title="Full Project Review" subtitle="Repository ZIP ingestion">
      {errorMessage && (
        <div
          role="alert"
          className="px-4 py-3 rounded-lg bg-error-container border border-error text-on-error-container flex flex-wrap items-center justify-between gap-3"
        >
          <div className="flex items-center gap-2.5">
            <AlertCircle className="w-4 h-4 text-error-text shrink-0" aria-hidden="true" />
            <span className="font-body text-body-sm">{errorMessage}</span>
          </div>
          {canRetry ? (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={isRetrying}
              onClick={() => void handleRetry()}
            >
              <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
              <span>{isRetrying ? "Retrying..." : "Retry analysis"}</span>
            </Button>
          ) : (
            currentStatus === "failed" && (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={handleResetSelection}
              >
                <span>Select another ZIP</span>
              </Button>
            )
          )}
        </div>
      )}

      {/* Drag-and-drop ZIP Upload Zone matching FullProjectReview.html */}
      <section
        onDragOver={(e) => {
          e.preventDefault();
          if (!isBusy) setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={cn(
          "bg-surface-container border border-dashed rounded-lg p-8 flex flex-col items-center justify-center text-center gap-4 transition-colors duration-state-change",
          isDragging ? "border-primary-accent bg-primary-container/20" : "border-outline"
        )}
      >
        <span className="inline-flex items-center justify-center w-12 h-12 rounded-lg bg-primary-container text-on-primary-container">
          <CloudUpload className="w-6 h-6" aria-hidden="true" />
        </span>

        <div className="flex flex-col gap-1 max-w-md">
          <h2 className="font-title text-title-md text-on-surface">
            Drop Python project .zip archive here
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant text-pretty">
            Supports archives up to 50 MB. Automatically parses pyproject.toml, requirements.txt,
            and excludes .venv or __pycache__.
          </p>
        </div>

        <input
          ref={fileInputRef}
          type="file"
          accept=".zip"
          onChange={handleFileInputChange}
          className="hidden"
        />

        <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
          <Button
            type="button"
            variant="primary"
            disabled={isBusy}
            onClick={() => fileInputRef.current?.click()}
          >
            <span>Select ZIP archive</span>
          </Button>
          {selectedFile && !activeReviewId && (
            <Button
              type="button"
              variant="secondary"
              disabled={isBusy}
              onClick={handleResetSelection}
            >
              <span>Clear selection</span>
            </Button>
          )}
        </div>
      </section>

      {/* Selected Archive Configuration (before upload starts) */}
      {selectedFile && !acceptedJob && (
        <section className="bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <span className="inline-flex items-center justify-center w-10 h-10 rounded bg-surface-container-high border border-outline-variant text-primary-accent">
                <FolderArchive className="w-5 h-5" aria-hidden="true" />
              </span>
              <div>
                <h3 className="font-title text-title-md text-on-surface">{selectedFile.name}</h3>
                <p className="font-code text-code-sm text-on-surface-variant tabular-nums">
                  {formatBytes(selectedFile.size)} · Ready to upload
                </p>
              </div>
            </div>

            <Button
              type="button"
              variant="primary"
              disabled={isUploading}
              onClick={() => void handleStartUpload()}
            >
              {isUploading ? (
                <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
              ) : (
                <Play className="w-4 h-4" aria-hidden="true" />
              )}
              <span>{isUploading ? `Uploading (${uploadPercent}%)...` : "Analyze ZIP archive"}</span>
            </Button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-3 border-t border-outline-variant">
            <label className="flex flex-col gap-1.5">
              <span className="font-label text-label-md text-on-surface">Project name</span>
              <Input
                type="text"
                value={projectName}
                disabled={isUploading}
                onChange={(e) => setProjectName(e.target.value)}
                placeholder="e.g. billing-worker-py"
              />
            </label>

            <label className="flex flex-col gap-1.5">
              <span className="font-label text-label-md text-on-surface">Ruleset</span>
              <select
                value={ruleset}
                disabled={isUploading}
                onChange={(e) => setRuleset(e.target.value)}
                className="w-full px-3 py-2 rounded bg-surface-container-low border border-outline-variant text-on-surface font-body text-body-md focus:outline-none focus:border-primary-accent focus:ring-1 focus:ring-primary-accent"
              >
                <option value="OWASP + PEP8">OWASP + PEP8</option>
                <option value="OWASP Security">OWASP Security</option>
                <option value="Quality & Bugs">Quality &amp; Bugs</option>
              </select>
            </label>
          </div>

          {isUploading && (
            <div className="flex flex-col gap-2 pt-2">
              <div className="flex items-center justify-between">
                <span className="font-label text-label-md text-on-surface">
                  Uploading archive to server...
                </span>
                <span className="font-code text-code-sm text-primary-accent tabular-nums">
                  {uploadPercent}%
                </span>
              </div>
              <div className="w-full h-2 rounded-full bg-surface-container-high overflow-hidden">
                <div
                  className="h-full bg-primary rounded-full transition-all duration-150"
                  style={{ width: `${uploadPercent}%` }}
                />
              </div>
            </div>
          )}
        </section>
      )}

      {/* Active Upload Info + Live Analysis Progress matching FullProjectReview.html */}
      {acceptedJob && (
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
          {/* Project Upload Information & Progress */}
          <article className="lg:col-span-7 bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col justify-between gap-5">
            <header className="flex items-start justify-between gap-4">
              <div className="flex items-center gap-3 min-w-0">
                <span className="inline-flex items-center justify-center w-10 h-10 rounded bg-surface-container-high border border-outline-variant text-primary-accent shrink-0">
                  <FolderArchive className="w-5 h-5" aria-hidden="true" />
                </span>
                <div className="flex flex-col min-w-0">
                  <h3 className="font-title text-title-md text-on-surface truncate">
                    {acceptedJob.archive_filename}
                  </h3>
                  <span className="font-code text-code-sm text-on-surface-variant tabular-nums truncate">
                    {formatBytes(acceptedJob.archive_size_bytes)} · SHA-256:{" "}
                    {truncateSha(acceptedJob.archive_sha256)}
                  </span>
                </div>
              </div>

              <Badge
                variant={
                  currentStatus === "completed"
                    ? "success"
                    : currentStatus === "failed"
                      ? "error"
                      : "info"
                }
              >
                <span
                  className={cn(
                    "w-1.5 h-1.5 rounded-full",
                    currentStatus === "completed"
                      ? "bg-success-text"
                      : currentStatus === "failed"
                        ? "bg-error-text"
                        : "bg-info-text animate-pulse"
                  )}
                  aria-hidden="true"
                />
                <span>
                  {currentStatus === "completed"
                    ? "Completed"
                    : currentStatus === "failed"
                      ? "Failed"
                      : currentStatus === "processing"
                        ? "Analyzing"
                        : "Pending"}
                </span>
              </Badge>
            </header>

            {/* Analysis Progress */}
            <div className="flex flex-col gap-3">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label text-label-md text-on-surface">
                  Stage {activeStage} of 3:{" "}
                  {statusData?.stage_label ?? "AST Parsing & Structure"}
                </span>
                <span className="font-code text-code-sm text-primary-accent tabular-nums">
                  {progressPct}%
                </span>
              </div>
              <div className="w-full h-2 rounded-full bg-surface-container-high overflow-hidden">
                <div
                  className={cn(
                    "h-full rounded-full transition-all duration-200",
                    currentStatus === "failed" ? "bg-error" : "bg-primary"
                  )}
                  style={{ width: `${progressPct}%` }}
                />
              </div>
              <div className="flex items-center justify-between gap-2 text-on-surface-variant">
                <span className="font-code text-code-sm truncate">
                  {statusData?.current_file
                    ? `Inspecting: ${statusData.current_file}`
                    : currentStatus === "failed"
                      ? "Analysis stopped"
                      : "Queued for safe ZIP extraction..."}
                </span>
                <span className="font-code text-code-sm tabular-nums shrink-0">
                  {statusData?.files_processed ?? 0} / {statusData?.files_total ?? 0} files
                </span>
              </div>
            </div>

            {/* Pipeline Stages */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2 border-t border-outline-variant">
              {PIPELINE_STAGES.map(({ stage, label }) => {
                const isDone =
                  currentStatus === "completed" ||
                  (currentStatus !== "failed" && activeStage > stage);
                const isActive = currentStatus !== "failed" && activeStage === stage && !isDone;
                return (
                  <div key={stage} className="flex items-center gap-2">
                    {isDone ? (
                      <CheckCircle2 className="w-4 h-4 text-success-text shrink-0" aria-hidden="true" />
                    ) : isActive ? (
                      <Loader2
                        className="w-4 h-4 text-primary-accent animate-spin shrink-0"
                        aria-hidden="true"
                      />
                    ) : (
                      <Circle className="w-4 h-4 text-on-surface-variant shrink-0" aria-hidden="true" />
                    )}
                    <span
                      className={cn(
                        "font-label text-label-sm",
                        isDone || isActive ? "text-on-surface" : "text-on-surface-variant"
                      )}
                    >
                      {label}
                    </span>
                  </div>
                );
              })}
            </div>
          </article>

          {/* File Count & Project Details */}
          <article className="lg:col-span-5 bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col justify-between gap-4">
            <header className="flex items-center justify-between">
              <h3 className="font-title text-title-md text-on-surface">Project details</h3>
              <span className="font-code text-code-sm text-on-surface-variant">
                {acceptedJob.project_name}
              </span>
            </header>

            <dl className="grid grid-cols-2 gap-4">
              <div className="bg-surface-container-low border border-outline-variant rounded p-3 flex flex-col gap-1">
                <dt className="font-label text-label-sm text-on-surface-variant">Python files</dt>
                <dd className="font-headline text-headline-md text-on-surface tabular-nums">
                  {statusData?.files_total ?? 0}
                </dd>
              </div>
              <div className="bg-surface-container-low border border-outline-variant rounded p-3 flex flex-col gap-1">
                <dt className="font-label text-label-sm text-on-surface-variant">Lines of code</dt>
                <dd className="font-headline text-headline-md text-on-surface tabular-nums">
                  {(statusData?.total_loc ?? 0).toLocaleString()}
                </dd>
              </div>
              <div className="bg-surface-container-low border border-outline-variant rounded p-3 flex flex-col gap-1">
                <dt className="font-label text-label-sm text-on-surface-variant">Target runtime</dt>
                <dd className="font-code text-code-md text-on-surface truncate">
                  {statusData?.python_version ?? "Detecting..."}
                </dd>
              </div>
              <div className="bg-surface-container-low border border-outline-variant rounded p-3 flex flex-col gap-1">
                <dt className="font-label text-label-sm text-on-surface-variant">Excluded items</dt>
                <dd className="font-code text-code-md text-on-surface-variant tabular-nums">
                  {statusData?.excluded_count ?? 0}
                </dd>
              </div>
            </dl>

            <footer className="pt-3 border-t border-outline-variant flex items-center justify-between">
              <span className="font-body text-body-sm text-on-surface-variant">
                {currentStatus === "completed"
                  ? "Analysis complete"
                  : currentStatus === "failed"
                    ? "Analysis failed"
                    : "Polling live status..."}
              </span>
              {activeReviewId && (
                <Link
                  to={`/reviews/${activeReviewId}`}
                  className="font-label text-label-md text-primary-accent hover:underline"
                >
                  Open results
                </Link>
              )}
            </footer>
          </article>
        </section>
      )}
    </AppShell>
  );
}
