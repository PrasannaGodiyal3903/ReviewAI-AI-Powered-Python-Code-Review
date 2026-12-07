import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ChevronRight,
  FileCode2,
  FilterX,
  Loader2,
  RefreshCw,
} from "lucide-react";
import { ApiError } from "@/api/client";
import { fetchReviewDetail } from "@/api/reviews";
import { AppShell } from "@/components/layout/AppShell";
import { FileTree } from "@/components/reviews/FileTree";
import {
  FindingSourceBadge,
  ReviewStatusBadge,
  SeverityBadge,
} from "@/components/reviews/ReviewBadges";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type {
  FindingListItem,
  FindingSource,
  ReviewDetailResponse,
  Severity,
} from "@/types/review";

const SEVERITY_CARDS: {
  key: Severity;
  label: string;
  textClass: string;
}[] = [
  { key: "critical", label: "Critical", textClass: "text-error-text" },
  { key: "high", label: "High", textClass: "text-warning-text" },
  { key: "medium", label: "Medium", textClass: "text-info-text" },
  { key: "low", label: "Low", textClass: "text-success-text" },
];

const SOURCE_OPTIONS: { value: FindingSource | ""; label: string }[] = [
  { value: "", label: "All sources" },
  { value: "ast", label: "Static AST" },
  { value: "ai", label: "AI Review" },
  { value: "ast+ai", label: "AST + AI" },
];

function formatLineRange(start: number, end: number): string {
  return start === end ? `L${start}` : `L${start}–L${end}`;
}

/** Project Analysis Results screen ("/reviews" and "/reviews/:reviewId") matching ProjectAnalysisResults.html. */
export function AnalysisResultsPage() {
  const { reviewId } = useParams<{ reviewId: string }>();

  const [severityFilter, setSeverityFilter] = useState<Severity | "">("");
  const [fileIdFilter, setFileIdFilter] = useState<string>("");
  const [sourceFilter, setSourceFilter] = useState<FindingSource | "">("");
  const [refreshKey, setRefreshKey] = useState(0);

  const [review, setReview] = useState<ReviewDetailResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isRefetching, setIsRefetching] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Reset filters when navigating to a different review ID.
  useEffect(() => {
    setSeverityFilter("");
    setFileIdFilter("");
    setSourceFilter("");
    setReview(null);
    setErrorMessage(null);
  }, [reviewId]);

  useEffect(() => {
    if (!reviewId) return;

    const controller = new AbortController();
    let cancelled = false;

    const isSameReview = review?.id === reviewId;
    if (!isSameReview) {
      setReview(null);
      setIsLoading(true);
    } else {
      setIsRefetching(true);
    }
    setErrorMessage(null);

    fetchReviewDetail(
      reviewId,
      {
        severity: severityFilter,
        fileId: fileIdFilter,
        source: sourceFilter,
      },
      controller.signal
    )
      .then((data) => {
        if (!cancelled) {
          setReview(data);
        }
      })
      .catch((err) => {
        if (cancelled || (err instanceof DOMException && err.name === "AbortError")) {
          return;
        }
        if (err instanceof ApiError) {
          if (err.status === 404) {
            setErrorMessage("Review not found. It may have been deleted or the ID is incorrect.");
          } else if (err.status === 422) {
            setErrorMessage("Invalid review ID format.");
          } else {
            setErrorMessage(err.message);
          }
        } else {
          setErrorMessage("Failed to load analysis results from ReviewAI backend.");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoading(false);
          setIsRefetching(false);
        }
      });

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [reviewId, severityFilter, fileIdFilter, sourceFilter, refreshKey]);

  // Group backend-returned findings by file_path.
  const groupedFindings = useMemo(() => {
    if (!review) return [];
    const groups = new Map<string, FindingListItem[]>();
    for (const finding of review.findings) {
      const list = groups.get(finding.file_path) ?? [];
      list.push(finding);
      groups.set(finding.file_path, list);
    }
    return Array.from(groups.entries());
  }, [review]);

  if (!reviewId) {
    return (
      <AppShell title="Project Analysis Results" subtitle="Select a review to inspect">
        <Card className="p-6 flex flex-col gap-4">
          <div className="flex flex-col gap-1">
            <h2 className="font-headline text-headline-md text-on-surface">
              No review selected
            </h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Run a Quick Review, upload a Python project ZIP archive, or open a completed run from
              Review History to inspect findings grouped by file and severity.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Link to="/quick-review" className={cn(buttonVariants({ variant: "primary", size: "sm" }))}>
              Start Quick Review
            </Link>
            <Link to="/project-review" className={cn(buttonVariants({ variant: "secondary", size: "sm" }))}>
              Upload ZIP Project
            </Link>
            <Link to="/history" className={cn(buttonVariants({ variant: "tertiary", size: "sm" }))}>
              Browse Review History
            </Link>
          </div>
        </Card>
      </AppShell>
    );
  }

  if (isLoading && !review) {
    return (
      <AppShell title="Project Analysis Results" subtitle="Loading review...">
        <Card className="p-8 flex items-center justify-center gap-3">
          <Loader2 className="w-5 h-5 text-primary-accent animate-spin" aria-hidden="true" />
          <span className="font-body text-body-md text-on-surface-variant">
            Loading analysis results...
          </span>
        </Card>
      </AppShell>
    );
  }

  if (errorMessage && !review) {
    return (
      <AppShell title="Project Analysis Results" subtitle="Unable to load review">
        <Card className="p-6 flex flex-col gap-4 border-error/60">
          <div className="flex items-center gap-2.5 text-error-text">
            <AlertCircle className="w-5 h-5 shrink-0" aria-hidden="true" />
            <h2 className="font-headline text-headline-md text-on-surface">
              Could not load review results
            </h2>
          </div>
          <p className="font-body text-body-sm text-on-surface-variant">{errorMessage}</p>
          <div className="flex flex-wrap items-center gap-3">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => setRefreshKey((k) => k + 1)}
            >
              <RefreshCw className="w-4 h-4" aria-hidden="true" />
              <span>Try again</span>
            </Button>
            <Link to="/history" className={cn(buttonVariants({ variant: "tertiary", size: "sm" }))}>
              Back to Review History
            </Link>
          </div>
        </Card>
      </AppShell>
    );
  }

  if (!review) {
    return null;
  }

  const totalFindings =
    review.counts.critical + review.counts.high + review.counts.medium + review.counts.low;
  const hasActiveFilters = Boolean(severityFilter || fileIdFilter || sourceFilter);
  const selectedFile = review.files.find((f) => f.id === fileIdFilter);
  const subtitle = `${review.project_name} · ${
    review.review_type === "zip" ? "ZIP Archive" : "Quick Review"
  }`;

  function clearFilters() {
    setSeverityFilter("");
    setFileIdFilter("");
    setSourceFilter("");
  }

  return (
    <AppShell title="Project Analysis Results" subtitle={subtitle}>
      {/* Status / Error / AI Warning Banners */}
      {errorMessage && (
        <div
          role="alert"
          className="px-4 py-3 rounded-lg bg-error-container border border-error text-on-error-container flex items-center gap-2.5"
        >
          <AlertCircle className="w-4 h-4 text-error-text shrink-0" aria-hidden="true" />
          <span className="font-body text-body-sm">{errorMessage}</span>
        </div>
      )}

      {review.status === "failed" && (
        <div
          role="alert"
          className="px-4 py-3 rounded-lg bg-error-container border border-error text-on-error-container flex flex-wrap items-center justify-between gap-3"
        >
          <div className="flex items-center gap-2.5">
            <AlertCircle className="w-4 h-4 text-error-text shrink-0" aria-hidden="true" />
            <span className="font-body text-body-sm">
              {review.error_message || "This review failed during processing."}
            </span>
          </div>
          <Link to="/history" className={cn(buttonVariants({ variant: "secondary", size: "sm" }))}>
            View in History
          </Link>
        </div>
      )}

      {(review.status === "pending" || review.status === "processing") && (
        <div className="px-4 py-3 rounded-lg bg-info-container border border-info text-on-info-container flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Loader2 className="w-4 h-4 text-info-text animate-spin shrink-0" aria-hidden="true" />
            <span className="font-body text-body-sm">
              Analysis is still {review.status}. Partial results are shown below.
            </span>
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => setRefreshKey((k) => k + 1)}
          >
            <RefreshCw className="w-4 h-4" aria-hidden="true" />
            <span>Refresh</span>
          </Button>
        </div>
      )}

      {review.ai_warning && (
        <div className="px-4 py-3 rounded-lg bg-warning-container border border-warning text-on-warning-container flex items-center gap-2.5">
          <AlertTriangle className="w-4 h-4 text-warning-text shrink-0" aria-hidden="true" />
          <span className="font-body text-body-sm">{review.ai_warning}</span>
        </div>
      )}

      {/* Project Health Summary matching ProjectAnalysisResults.html */}
      <section
        aria-label="Project health summary"
        className="bg-surface-container border border-outline-variant rounded-lg p-5 grid grid-cols-1 md:grid-cols-12 gap-5 items-center"
      >
        <div className="md:col-span-5 flex items-center gap-4">
          <div
            title={
              review.health_score_is_heuristic
                ? "ReviewAI project-specific heuristic score (0–100), not CVSS"
                : undefined
            }
            className="w-16 h-16 rounded-lg bg-surface-container-high border border-outline-variant flex flex-col items-center justify-center shrink-0"
          >
            <span className="font-headline text-headline-lg text-on-surface tabular-nums">
              {review.health_score ?? "—"}
            </span>
            <span className="font-label text-label-sm text-on-surface-variant">/ 100</span>
          </div>

          <div className="flex flex-col gap-1 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-title text-title-md text-on-surface">Project health score</h2>
              <ReviewStatusBadge status={review.status} />
            </div>
            <p className="font-body text-body-sm text-on-surface-variant tabular-nums">
              {review.files_total} Python {review.files_total === 1 ? "file" : "files"} ·{" "}
              {review.total_loc.toLocaleString()} LOC · {totalFindings}{" "}
              {totalFindings === 1 ? "finding" : "findings"} detected
            </p>
            <p className="font-label text-label-sm text-on-surface-variant">
              Heuristic score (not CVSS) · {review.ruleset}
              {review.python_version ? ` · ${review.python_version}` : ""}
            </p>
          </div>
        </div>

        {/* Clickable Severity Summary Filters */}
        <div className="md:col-span-7 grid grid-cols-2 sm:grid-cols-4 gap-3">
          {SEVERITY_CARDS.map(({ key, label, textClass }) => {
            const isSelected = severityFilter === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => setSeverityFilter(isSelected ? "" : key)}
                className={cn(
                  "bg-surface-container-low border rounded p-3 flex items-center justify-between text-left transition-colors duration-state-change",
                  isSelected
                    ? "border-primary-accent bg-surface-container-high"
                    : "border-outline-variant hover:bg-surface-container-high/60"
                )}
              >
                <span className={cn("font-label text-label-md", textClass)}>{label}</span>
                <span className="font-headline text-headline-md text-on-surface tabular-nums">
                  {review.counts[key]}
                </span>
              </button>
            );
          })}
        </div>
      </section>

      {/* Backend API Filter Controls */}
      <section
        aria-label="Finding filters"
        className="bg-surface-container border border-outline-variant rounded-lg px-4 py-3 flex flex-wrap items-center justify-between gap-3"
      >
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-label text-label-md text-on-surface-variant mr-1">Source:</span>
          {SOURCE_OPTIONS.map((opt) => (
            <button
              key={opt.value || "all"}
              type="button"
              onClick={() => setSourceFilter(opt.value)}
              className={cn(
                "px-3 py-1 rounded font-label text-label-md border transition-colors duration-state-change",
                sourceFilter === opt.value
                  ? "bg-primary-container text-on-primary-container border-primary-accent"
                  : "bg-surface-container-low text-on-surface-variant border-outline-variant hover:text-on-surface hover:bg-surface-container-high"
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {selectedFile && (
            <Badge variant="neutral" className="font-code text-code-sm">
              File: {selectedFile.file_path}
            </Badge>
          )}
          {severityFilter && (
            <Badge variant="neutral" className="capitalize">
              Severity: {severityFilter}
            </Badge>
          )}
          {isRefetching && (
            <Loader2 className="w-4 h-4 text-primary-accent animate-spin" aria-hidden="true" />
          )}
          {hasActiveFilters && (
            <Button type="button" variant="tertiary" size="sm" onClick={clearFilters}>
              <FilterX className="w-4 h-4" aria-hidden="true" />
              <span>Reset filters</span>
            </Button>
          )}
        </div>
      </section>

      {/* Split Pane: File Explorer (Left) + Grouped Findings (Right) */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <FileTree
          files={review.files}
          selectedFileId={fileIdFilter}
          onSelectFile={setFileIdFilter}
        />

        <div className="lg:col-span-8 flex flex-col gap-5">
          {/* Parse/Resource-limit warnings for skipped files */}
          {review.files.some((f) => f.parse_error) && (
            <Card className="p-4 border-warning/60 flex flex-col gap-2">
              <div className="flex items-center gap-2 text-warning-text">
                <AlertTriangle className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span className="font-title text-title-sm text-on-surface">
                  Files skipped or with syntax errors
                </span>
              </div>
              <ul className="flex flex-col gap-1 font-code text-code-sm text-on-surface-variant">
                {review.files
                  .filter((f) => f.parse_error)
                  .map((f) => (
                    <li key={f.id}>
                      <span className="text-on-surface">{f.file_path}</span>: {f.parse_error}
                    </li>
                  ))}
              </ul>
            </Card>
          )}

          {groupedFindings.length === 0 ? (
            <Card className="p-8 flex flex-col items-center justify-center text-center gap-3">
              <CheckCircle2 className="w-8 h-8 text-success-text" aria-hidden="true" />
              <div className="flex flex-col gap-1">
                <h3 className="font-title text-title-md text-on-surface">
                  {hasActiveFilters ? "No findings match the selected filters" : "No findings detected"}
                </h3>
                <p className="font-body text-body-sm text-on-surface-variant">
                  {hasActiveFilters
                    ? "Try clearing one or more severity, file, or source filters."
                    : "Static AST analysis completed without detecting security, bug, performance, or quality issues."}
                </p>
              </div>
              {hasActiveFilters && (
                <Button type="button" variant="secondary" size="sm" onClick={clearFilters}>
                  Reset filters
                </Button>
              )}
            </Card>
          ) : (
            groupedFindings.map(([filePath, fileFindings]) => (
              <section
                key={filePath}
                className="bg-surface-container border border-outline-variant rounded-lg overflow-hidden"
              >
                <header className="px-4 py-3 bg-surface-container-high border-b border-outline-variant flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <FileCode2 className="w-[18px] h-[18px] text-on-surface-variant shrink-0" aria-hidden="true" />
                    <span className="font-code text-code-md text-on-surface truncate">
                      {filePath}
                    </span>
                  </div>
                  <span className="font-label text-label-sm text-on-surface-variant tabular-nums shrink-0">
                    {fileFindings.length} {fileFindings.length === 1 ? "finding" : "findings"}
                  </span>
                </header>

                <div className="divide-y divide-outline-variant">
                  {fileFindings.map((finding) => (
                    <Link
                      key={finding.id}
                      to={`/reviews/${review.id}/findings/${finding.id}`}
                      className="p-4 flex items-start justify-between gap-4 hover:bg-surface-container-high transition-colors duration-state-change block"
                    >
                      <div className="flex flex-col gap-1.5 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <SeverityBadge severity={finding.severity} />
                          <FindingSourceBadge source={finding.source} />
                          <Badge variant="neutral" className="rounded px-2 py-0.5 text-label-sm capitalize">
                            {finding.category}
                          </Badge>
                          <span className="font-code text-code-sm text-on-surface-variant tabular-nums">
                            {finding.rule_id} · {formatLineRange(finding.line_start, finding.line_end)}
                          </span>
                        </div>

                        <h3 className="font-title text-title-md text-on-surface">
                          {finding.title}
                        </h3>
                        <p className="font-body text-body-sm text-on-surface-variant">
                          {finding.summary}
                        </p>
                      </div>

                      <ChevronRight
                        className="w-[18px] h-[18px] text-on-surface-variant shrink-0 mt-1"
                        aria-hidden="true"
                      />
                    </Link>
                  ))}
                </div>
              </section>
            ))
          )}
        </div>
      </section>
    </AppShell>
  );
}
