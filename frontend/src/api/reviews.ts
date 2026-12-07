import { API_BASE, ApiError, apiRequest } from "@/api/client";
import type {
  DashboardSummaryResponse,
  FindingSource,
  ProjectReviewAcceptedResponse,
  QuickReviewRequest,
  QuickReviewResponse,
  ReviewDetailResponse,
  ReviewHistoryResponse,
  ReviewStatusResponse,
  ReviewType,
  Severity,
} from "@/types/review";

export interface RetryReviewResponse {
  review_id: string;
  status: string;
  message: string;
}

export interface ReviewDetailFilters {
  severity?: Severity | "";
  fileId?: string;
  source?: FindingSource | "";
}

/** Submit a single Python file for synchronous AST + AI review. */
export function submitQuickReview(payload: QuickReviewRequest): Promise<QuickReviewResponse> {
  return apiRequest<QuickReviewResponse>("/api/reviews/quick", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

/**
 * Upload a .zip Python project archive to POST /api/reviews/project.
 * Uses XMLHttpRequest so the UI can display real upload byte progress.
 */
export function uploadProjectZip(
  file: File,
  options?: {
    projectName?: string;
    ruleset?: string;
    onProgress?: (percent: number) => void;
  }
): Promise<ProjectReviewAcceptedResponse> {
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    formData.append("file", file);
    if (options?.projectName?.trim()) {
      formData.append("project_name", options.projectName.trim());
    }
    if (options?.ruleset?.trim()) {
      formData.append("ruleset", options.ruleset.trim());
    }

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/api/reviews/project`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && options?.onProgress) {
        const pct = Math.min(100, Math.round((event.loaded / event.total) * 100));
        options.onProgress(pct);
      }
    };

    xhr.onload = () => {
      let parsed: unknown = null;
      try {
        parsed = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        parsed = null;
      }

      if (xhr.status >= 200 && xhr.status < 300 && parsed) {
        resolve(parsed as ProjectReviewAcceptedResponse);
        return;
      }

      let message = `Upload failed with status ${xhr.status}`;
      if (parsed && typeof parsed === "object" && "detail" in parsed) {
        const detail = (parsed as { detail: unknown }).detail;
        if (typeof detail === "string") {
          message = detail;
        }
      }
      reject(new ApiError(xhr.status, message));
    };

    xhr.onerror = () => {
      reject(new ApiError(0, "Network error while uploading ZIP archive."));
    };

    xhr.send(formData);
  });
}

/** Poll GET /api/reviews/{review_id}/status for background ZIP processing progress. */
export function fetchReviewStatus(
  reviewId: string,
  signal?: AbortSignal
): Promise<ReviewStatusResponse> {
  return apiRequest<ReviewStatusResponse>(`/api/reviews/${reviewId}/status`, {
    signal,
  });
}

/** Fetch GET /api/reviews/{review_id} with optional backend query filters. */
export function fetchReviewDetail(
  reviewId: string,
  filters?: ReviewDetailFilters,
  signal?: AbortSignal
): Promise<ReviewDetailResponse> {
  const params = new URLSearchParams();
  if (filters?.severity) params.set("severity", filters.severity);
  if (filters?.fileId) params.set("file_id", filters.fileId);
  if (filters?.source) params.set("source", filters.source);

  const qs = params.toString();
  const path = qs ? `/api/reviews/${reviewId}?${qs}` : `/api/reviews/${reviewId}`;
  return apiRequest<ReviewDetailResponse>(path, { signal });
}

export interface ReviewHistoryQuery {
  search?: string;
  type?: "all" | ReviewType;
  page?: number;
  pageSize?: number;
}

/** Fetch GET /api/dashboard/summary for workspace KPIs, severity counts, and recent reviews. */
export function fetchDashboardSummary(signal?: AbortSignal): Promise<DashboardSummaryResponse> {
  return apiRequest<DashboardSummaryResponse>("/api/dashboard/summary", {
    signal,
  });
}

/** Fetch GET /api/reviews with search, review type filter, and pagination. */
export function fetchReviewHistory(
  query: ReviewHistoryQuery,
  signal?: AbortSignal
): Promise<ReviewHistoryResponse> {
  const params = new URLSearchParams();
  if (query.search?.trim()) params.set("search", query.search.trim());
  if (query.type) params.set("type", query.type);
  if (query.page) params.set("page", String(query.page));
  if (query.pageSize) params.set("page_size", String(query.pageSize));

  const qs = params.toString();
  return apiRequest<ReviewHistoryResponse>(qs ? `/api/reviews?${qs}` : "/api/reviews", {
    signal,
  });
}

/** Trigger POST /api/reviews/{review_id}/retry for a failed review with stored files. */
export function retryReview(reviewId: string): Promise<RetryReviewResponse> {
  return apiRequest<RetryReviewResponse>(`/api/reviews/${reviewId}/retry`, {
    method: "POST",
  });
}
