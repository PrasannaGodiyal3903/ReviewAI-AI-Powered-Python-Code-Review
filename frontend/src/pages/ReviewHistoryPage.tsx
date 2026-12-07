import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Loader2, RefreshCw, RotateCcw, Search } from "lucide-react";
import { ApiError } from "@/api/client";
import { fetchReviewHistory, retryReview } from "@/api/reviews";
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
import { cn } from "@/lib/utils";
import type { ReviewHistoryResponse, ReviewType } from "@/types/review";

const TYPE_FILTERS: { value: "all" | ReviewType; label: string }[] = [
  { value: "all", label: "All runs" },
  { value: "zip", label: "Project ZIP" },
  { value: "quick", label: "Quick file" },
];

const PAGE_SIZE = 10;

/** Paginated, searchable Review History screen ("/history") matching ReviewHistory.html. */
export function ReviewHistoryPage() {
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<"all" | ReviewType>("all");
  const [page, setPage] = useState(1);
  const [refreshKey, setRefreshKey] = useState(0);

  const [data, setData] = useState<ReviewHistoryResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [retryingId, setRetryingId] = useState<string | null>(null);

  // Debounce search input slightly so rapid typing cancels smoothly.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput);
      setPage(1);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;

    setIsLoading(true);
    setErrorMessage(null);

    fetchReviewHistory(
      {
        search: debouncedSearch,
        type: typeFilter,
        page,
        pageSize: PAGE_SIZE,
      },
      controller.signal
    )
      .then((res) => {
        if (!cancelled) {
          setData(res);
        }
      })
      .catch((err) => {
        if (cancelled || (err instanceof DOMException && err.name === "AbortError")) {
          return;
        }
        if (err instanceof ApiError) {
          setErrorMessage(err.message);
        } else {
          setErrorMessage("Failed to load review history from ReviewAI backend.");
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
  }, [debouncedSearch, typeFilter, page, refreshKey]);

  async function handleRetry(reviewId: string) {
    setErrorMessage(null);
    setRetryingId(reviewId);
    try {
      await retryReview(reviewId);
      setRefreshKey((k) => k + 1);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Could not queue retry for that review.");
      }
    } finally {
      setRetryingId(null);
    }
  }

  function handleTypeChange(nextType: "all" | ReviewType) {
    setTypeFilter(nextType);
    setPage(1);
  }

  function handleResetFilters() {
    setSearchInput("");
    setDebouncedSearch("");
    setTypeFilter("all");
    setPage(1);
  }

  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const items = data?.items ?? [];
  const hasActiveJobs = items.some((r) => r.status === "pending" || r.status === "processing");

  // Auto-refresh History while any visible review is pending or processing (e.g., after Retry).
  useEffect(() => {
    if (!hasActiveJobs) return;
    const timer = window.setInterval(() => {
      setRefreshKey((k) => k + 1);
    }, 1500);
    return () => window.clearInterval(timer);
  }, [hasActiveJobs]);
  const startIndex = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const endIndex = Math.min(total, (page - 1) * PAGE_SIZE + items.length);
  const hasFilters = Boolean(debouncedSearch.trim() || typeFilter !== "all");

  return (
    <AppShell
      title="Review History"
      subtitle={data ? `${total.toLocaleString()} total runs` : "Past analysis runs"}
    >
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

      {/* Search & Filter Toolbar matching ReviewHistory.html */}
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div className="w-full sm:w-96">
          <label className="flex flex-col gap-1.5">
            <span className="sr-only">Search review history</span>
            <div className="relative flex items-center">
              <Search
                className="w-[18px] h-[18px] text-on-surface-variant absolute left-3 pointer-events-none"
                aria-hidden="true"
              />
              <input
                type="search"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search project or archive name..."
                className="w-full pl-9 pr-3 py-2 rounded bg-surface-container border border-outline-variant text-on-surface placeholder:text-on-surface-variant font-body text-body-sm focus:outline-none focus:border-primary-accent focus:ring-1 focus:ring-primary-accent transition-colors duration-state-change"
              />
            </div>
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {TYPE_FILTERS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => handleTypeChange(opt.value)}
              className={cn(
                "px-3 py-1.5 rounded border font-label text-label-md transition-colors duration-state-change",
                typeFilter === opt.value
                  ? "bg-surface-container-high border-outline-variant text-on-surface"
                  : "bg-surface-container border-outline-variant text-on-surface-variant hover:text-on-surface"
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </section>

      {/* Searchable History Table */}
      {isLoading && !data ? (
        <Card className="p-8 flex items-center justify-center gap-3">
          <Loader2 className="w-5 h-5 text-primary-accent animate-spin" aria-hidden="true" />
          <span className="font-body text-body-md text-on-surface-variant">
            Loading review history...
          </span>
        </Card>
      ) : items.length === 0 ? (
        <Card className="p-8 flex flex-col items-center justify-center text-center gap-3">
          <h2 className="font-title text-title-md text-on-surface">
            {hasFilters ? "No matching reviews found" : "No code reviews yet"}
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            {hasFilters
              ? "Try adjusting your search query or switching the review type filter."
              : "Submit a single Python file or upload a ZIP archive to build your review history."}
          </p>
          {hasFilters && (
            <Button type="button" variant="secondary" size="sm" onClick={handleResetFilters}>
              Reset filters
            </Button>
          )}
        </Card>
      ) : (
        <section className="bg-surface-container border border-outline-variant rounded-lg overflow-hidden">
          <Table className="border-0 rounded-none">
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Review date</TableHead>
                <TableHead>Project name</TableHead>
                <TableHead>Files analyzed</TableHead>
                <TableHead>Issue counts</TableHead>
                <TableHead>Health score</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Details</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((review) => {
                const lead = getLeadFindingBadge(review);
                const canRetry = review.status === "failed" && review.files_total > 0;
                return (
                  <TableRow key={review.id}>
                    <TableCell className="py-3.5 tabular-nums">
                      <span className="font-body text-body-sm text-on-surface-variant">
                        {formatReviewDate(review.created_at)}
                      </span>
                    </TableCell>
                    <TableCell className="py-3.5">
                      <div className="flex flex-col">
                        <span className="font-title text-title-sm text-on-surface">
                          {review.project_name}
                        </span>
                        <span className="font-code text-code-sm text-on-surface-variant">
                          {review.review_type === "zip" ? "ZIP archive" : "Quick review"}
                          {review.archive_filename ? ` · ${review.archive_filename}` : ""}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell className="py-3.5 tabular-nums">
                      <span className="font-body text-body-sm text-on-surface">
                        {review.files_total > 0 ? review.files_total : "—"}
                      </span>
                    </TableCell>
                    <TableCell className="py-3.5 tabular-nums">
                      {review.status === "failed" ? (
                        <span className="font-body text-body-sm text-error-text">
                          {review.error_message || "Failed"}
                        </span>
                      ) : (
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
                      )}
                    </TableCell>
                    <TableCell className="py-3.5 tabular-nums">
                      <span className="font-code text-code-sm text-on-surface">
                        {review.health_score !== null ? `${review.health_score}/100` : "—"}
                      </span>
                    </TableCell>
                    <TableCell className="py-3.5">
                      <ReviewStatusBadge status={review.status} />
                    </TableCell>
                    <TableCell className="py-3.5 text-right">
                      <div className="inline-flex items-center gap-3">
                        {canRetry && (
                          <button
                            type="button"
                            disabled={retryingId === review.id}
                            onClick={() => void handleRetry(review.id)}
                            className="inline-flex items-center gap-1 font-label text-label-md text-warning-text hover:underline disabled:opacity-50"
                          >
                            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                            <span>{retryingId === review.id ? "Retrying..." : "Retry"}</span>
                          </button>
                        )}
                        <Link
                          to={`/reviews/${review.id}`}
                          className="font-label text-label-md text-primary-accent hover:underline"
                        >
                          Open
                        </Link>
                      </div>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>

          <footer className="px-4 py-3 bg-surface-container-high border-t border-outline-variant flex flex-wrap items-center justify-between gap-3">
            <span className="font-label text-label-sm text-on-surface-variant tabular-nums">
              Showing {startIndex}–{endIndex} of {total.toLocaleString()} reviews · Page {page} of{" "}
              {totalPages}
            </span>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={page <= 1 || isLoading}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={page >= totalPages || isLoading}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next
              </Button>
            </div>
          </footer>
        </section>
      )}
    </AppShell>
  );
}
