import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  Bug,
  Code2,
  FileCheck2,
  FileCode2,
  FolderArchive,
  Loader2,
  RefreshCw,
} from "lucide-react";
import { ApiError } from "@/api/client";
import { fetchDashboardSummary } from "@/api/reviews";
import { AppShell } from "@/components/layout/AppShell";
import { ReviewStatusBadge } from "@/components/reviews/ReviewBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatReviewDate, getLeadFindingBadge } from "@/lib/formatters";
import type { DashboardSummaryResponse, Severity } from "@/types/review";

const SEVERITY_ROWS: {
  key: Severity;
  label: string;
  dotClass: string;
  barClass: string;
}[] = [
  { key: "critical", label: "Critical", dotClass: "bg-error-text", barClass: "bg-error" },
  { key: "high", label: "High", dotClass: "bg-warning-text", barClass: "bg-warning" },
  { key: "medium", label: "Medium", dotClass: "bg-info-text", barClass: "bg-info" },
  { key: "low", label: "Low", dotClass: "bg-success-text", barClass: "bg-success" },
];

/** Workspace dashboard screen ("/dashboard") matching Stitch Dashboard.html. */
export function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;

    setIsLoading(true);
    setErrorMessage(null);

    fetchDashboardSummary(controller.signal)
      .then((data) => {
        if (!cancelled) {
          setSummary(data);
        }
      })
      .catch((err) => {
        if (cancelled || (err instanceof DOMException && err.name === "AbortError")) {
          return;
        }
        if (err instanceof ApiError) {
          setErrorMessage(err.message);
        } else {
          setErrorMessage("Failed to load dashboard metrics from ReviewAI backend.");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoading(false);
        }
      });

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [refreshKey]);

  const totalDistIssues = summary
    ? summary.severity_distribution.critical +
      summary.severity_distribution.high +
      summary.severity_distribution.medium +
      summary.severity_distribution.low
    : 0;

  return (
    <AppShell title="Dashboard" subtitle="Workspace overview">
      {errorMessage && (
        <div
          role="alert"
          className="px-4 py-3 rounded-lg bg-error-container border border-error text-on-error-container flex flex-wrap items-center justify-between gap-3"
        >
          <div className="flex items-center gap-2.5">
            <AlertCircle className="w-4 h-4 text-error-text shrink-0" aria-hidden="true" />
            <span className="font-body text-body-sm">{errorMessage}</span>
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => setRefreshKey((k) => k + 1)}
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      )}

      {isLoading && !summary ? (
        <Card className="p-8 flex items-center justify-center gap-3">
          <Loader2 className="w-5 h-5 text-primary-accent animate-spin" aria-hidden="true" />
          <span className="font-body text-body-md text-on-surface-variant">
            Loading workspace summary...
          </span>
        </Card>
      ) : (
        <>
          {/* Top KPI Metrics matching Dashboard.html */}
          <section aria-label="Review metrics" className="grid grid-cols-1 md:grid-cols-3 gap-5 items-stretch">
            <article className="h-full bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col justify-between gap-3">
              <header className="flex items-center justify-between gap-2">
                <h2 className="font-label text-label-md text-on-surface-variant">Total reviews</h2>
                <FileCheck2 className="w-[18px] h-[18px] text-on-surface-variant" aria-hidden="true" />
              </header>
              <div className="flex items-baseline justify-between gap-3">
                <p className="font-display text-display-lg text-on-surface tabular-nums">
                  {(summary?.total_reviews ?? 0).toLocaleString()}
                </p>
                <span className="font-label text-label-sm text-on-surface-variant">
                  Saved in PostgreSQL
                </span>
              </div>
            </article>

            <article className="h-full bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col justify-between gap-3">
              <header className="flex items-center justify-between gap-2">
                <h2 className="font-label text-label-md text-on-surface-variant">
                  Python files analyzed
                </h2>
                <FileCode2 className="w-[18px] h-[18px] text-on-surface-variant" aria-hidden="true" />
              </header>
              <div className="flex items-baseline justify-between gap-3">
                <p className="font-display text-display-lg text-on-surface tabular-nums">
                  {(summary?.total_files_analyzed ?? 0).toLocaleString()}
                </p>
                <span className="font-label text-label-sm text-on-surface-variant tabular-nums">
                  {(summary?.total_loc_scanned ?? 0).toLocaleString()} LOC scanned
                </span>
              </div>
            </article>

            <article className="h-full bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col justify-between gap-3">
              <header className="flex items-center justify-between gap-2">
                <h2 className="font-label text-label-md text-on-surface-variant">
                  Issues detected
                </h2>
                <Bug className="w-[18px] h-[18px] text-on-surface-variant" aria-hidden="true" />
              </header>
              <div className="flex items-baseline justify-between gap-3">
                <p className="font-display text-display-lg text-on-surface tabular-nums">
                  {(summary?.total_issues_detected ?? 0).toLocaleString()}
                </p>
                <span
                  className={`font-label text-label-sm tabular-nums ${
                    (summary?.severity_distribution.critical ?? 0) > 0
                      ? "text-error-text"
                      : "text-on-surface-variant"
                  }`}
                >
                  {(summary?.severity_distribution.critical ?? 0).toLocaleString()} critical
                </span>
              </div>
            </article>
          </section>

          {/* Severity Distribution & Quick Actions */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
            <div className="lg:col-span-8 bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col justify-between gap-5">
              <header className="flex items-center justify-between gap-4">
                <div className="flex flex-col gap-0.5">
                  <h2 className="font-title text-title-md text-on-surface">
                    Severity distribution
                  </h2>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    {totalDistIssues > 0
                      ? `Breakdown of ${totalDistIssues.toLocaleString()} findings across ${(
                          summary?.total_reviews ?? 0
                        ).toLocaleString()} reviews`
                      : "No findings recorded across workspace reviews yet"}
                  </p>
                </div>
                <span className="font-code text-code-sm text-on-surface-variant tabular-nums">
                  n = {totalDistIssues.toLocaleString()}
                </span>
              </header>

              {/* Stacked Bar */}
              <div
                className="w-full h-3 rounded-full bg-surface-container-high overflow-hidden flex gap-0.5"
                role="img"
                aria-label={`Severity distribution: ${summary?.severity_distribution.critical ?? 0} Critical, ${summary?.severity_distribution.high ?? 0} High, ${summary?.severity_distribution.medium ?? 0} Medium, ${summary?.severity_distribution.low ?? 0} Low`}
              >
                {totalDistIssues > 0 &&
                  SEVERITY_ROWS.map(({ key, barClass }) => {
                    const count = summary?.severity_distribution[key] ?? 0;
                    if (count === 0) return null;
                    const widthPct = (count / totalDistIssues) * 100;
                    return (
                      <div
                        key={key}
                        className={`h-full ${barClass}`}
                        style={{ width: `${widthPct}%` }}
                      />
                    );
                  })}
              </div>

              {/* Breakdown Rows */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-1">
                {SEVERITY_ROWS.map(({ key, label, dotClass }) => {
                  const count = summary?.severity_distribution[key] ?? 0;
                  const pct =
                    totalDistIssues > 0 ? ((count / totalDistIssues) * 100).toFixed(1) : "0.0";
                  return (
                    <div
                      key={key}
                      className="bg-surface-container-low border border-outline-variant rounded p-3 flex flex-col gap-1.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1.5">
                          <span className={`w-2 h-2 rounded-full ${dotClass}`} aria-hidden="true" />
                          <span className="font-label text-label-md text-on-surface-variant">
                            {label}
                          </span>
                        </span>
                        <span className="font-code text-code-sm text-on-surface-variant tabular-nums">
                          {pct}%
                        </span>
                      </div>
                      <span className="font-headline text-headline-md text-on-surface tabular-nums">
                        {count.toLocaleString()}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Quick Actions */}
            <div className="lg:col-span-4 flex flex-col gap-4">
              <Link
                to="/quick-review"
                className="flex-1 bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col justify-between gap-3 hover:bg-surface-container-high hover:border-outline transition-colors duration-state-change"
              >
                <header className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span className="inline-flex items-center justify-center w-8 h-8 rounded bg-primary-container text-on-primary-container">
                      <Code2 className="w-[18px] h-[18px]" aria-hidden="true" />
                    </span>
                    <h3 className="font-title text-title-md text-on-surface">
                      Quick Python review
                    </h3>
                  </div>
                  <ArrowRight className="w-[18px] h-[18px] text-on-surface-variant" aria-hidden="true" />
                </header>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Paste or upload a single .py module for AST static checks and AI explanations.
                </p>
              </Link>

              <Link
                to="/project-review"
                className="flex-1 bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col justify-between gap-3 hover:bg-surface-container-high hover:border-outline transition-colors duration-state-change"
              >
                <header className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span className="inline-flex items-center justify-center w-8 h-8 rounded bg-surface-container-high text-primary-accent border border-outline-variant">
                      <FolderArchive className="w-[18px] h-[18px]" aria-hidden="true" />
                    </span>
                    <h3 className="font-title text-title-md text-on-surface">
                      Full project ZIP review
                    </h3>
                  </div>
                  <ArrowRight className="w-[18px] h-[18px] text-on-surface-variant" aria-hidden="true" />
                </header>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Upload a zipped Python repository (up to 50 MB) for multi-file AST and security
                  analysis.
                </p>
              </Link>
            </div>
          </section>

          {/* Recent Reviews Table */}
          <section className="flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h2 className="font-title text-title-md text-on-surface">Recent reviews</h2>
              <Link to="/history" className="font-label text-label-md text-primary-accent hover:underline">
                View all history
              </Link>
            </div>

            {!summary || summary.recent_reviews.length === 0 ? (
              <Card className="p-6 flex flex-col items-center justify-center text-center gap-2">
                <p className="font-title text-title-sm text-on-surface">No reviews yet</p>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Run a Quick Python review or upload a ZIP archive to populate recent activity.
                </p>
              </Card>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow className="hover:bg-transparent">
                    <TableHead>Project / File</TableHead>
                    <TableHead>Analyzed</TableHead>
                    <TableHead>Files</TableHead>
                    <TableHead>Findings</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Action</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {summary.recent_reviews.map((review) => {
                    const lead = getLeadFindingBadge(review);
                    return (
                      <TableRow key={review.id}>
                        <TableCell>
                          <div className="flex flex-col">
                            <span className="font-title text-title-sm text-on-surface">
                              {review.project_name}
                            </span>
                            <span className="font-code text-code-sm text-on-surface-variant">
                              {review.review_type === "zip" ? "ZIP archive" : "Quick review"}
                              {review.python_version ? ` · ${review.python_version}` : ""}
                            </span>
                          </div>
                        </TableCell>
                        <TableCell className="tabular-nums">
                          <span className="font-body text-body-sm text-on-surface-variant">
                            {formatReviewDate(review.created_at)}
                          </span>
                        </TableCell>
                        <TableCell className="tabular-nums">
                          <span className="font-body text-body-sm text-on-surface">
                            {review.files_total}
                          </span>
                        </TableCell>
                        <TableCell className="tabular-nums">
                          <div className="flex items-center gap-2">
                            <Badge variant={lead.variant} className="px-2 py-0.5 text-label-sm">
                              {lead.label}
                            </Badge>
                            {lead.othersCount > 0 && (
                              <span className="font-body text-body-sm text-on-surface-variant">
                                {lead.othersCount} others
                              </span>
                            )}
                          </div>
                        </TableCell>
                        <TableCell>
                          <ReviewStatusBadge status={review.status} />
                        </TableCell>
                        <TableCell className="text-right">
                          <Link
                            to={`/reviews/${review.id}`}
                            className="font-label text-label-md text-primary-accent hover:underline"
                          >
                            Open results
                          </Link>
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            )}
          </section>
        </>
      )}
    </AppShell>
  );
}
