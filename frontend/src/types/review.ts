/** TypeScript interfaces aligned strictly with FastAPI Pydantic schemas. */

export type Severity = "critical" | "high" | "medium" | "low";
export type FindingCategory = "security" | "bug" | "performance" | "quality";
export type FindingSource = "ast" | "ai" | "ast+ai";
export type ReviewStatus = "pending" | "processing" | "completed" | "failed";
export type ReviewType = "quick" | "zip";

export interface SeverityCounts {
  critical: number;
  high: number;
  medium: number;
  low: number;
}

export interface QuickReviewRequest {
  filename: string;
  code: string;
  python_version: string | null;
  ruleset: string;
}

export interface QuickReviewResponse {
  review_id: string;
  status: ReviewStatus;
  health_score: number | null;
  total_findings: number;
  ai_warning: string | null;
}

export interface ProjectReviewAcceptedResponse {
  review_id: string;
  project_name: string;
  archive_filename: string;
  archive_size_bytes: number;
  archive_sha256: string;
  status: ReviewStatus;
}

export interface ReviewStatusResponse {
  review_id: string;
  status: ReviewStatus;
  current_stage: number;
  stage_label: string;
  progress_pct: number;
  current_file: string | null;
  files_processed: number;
  files_total: number;
  total_loc: number;
  excluded_count: number;
  python_version: string | null;
  error_message: string | null;
}

export interface ReviewFileSummary {
  id: string;
  file_path: string;
  loc: number;
  parse_error: string | null;
  finding_count: number;
}

export interface FindingListItem {
  id: string;
  file_id: string;
  file_path: string;
  rule_id: string;
  cwe_id: string | null;
  source: FindingSource;
  severity: Severity;
  category: FindingCategory;
  confidence: number;
  title: string;
  summary: string;
  line_start: number;
  line_end: number;
}

export interface ReviewDetailResponse {
  id: string;
  project_name: string;
  review_type: ReviewType;
  ruleset: string;
  python_version: string | null;
  status: ReviewStatus;
  health_score: number | null;
  health_score_is_heuristic: boolean;
  files_total: number;
  total_loc: number;
  excluded_count: number;
  counts: SeverityCounts;
  ai_warning: string | null;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
  files: ReviewFileSummary[];
  findings: FindingListItem[];
}

export interface FindingDetailResponse {
  id: string;
  review_id: string;
  file_id: string;
  file_path: string;
  rule_id: string;
  cwe_id: string | null;
  source: FindingSource;
  severity: Severity;
  category: FindingCategory;
  confidence: number;
  title: string;
  summary: string;
  line_start: number;
  line_end: number;
  code_snippet: string;
  why_it_fails: string;
  production_impact: string;
  suggested_fix_title: string;
  suggested_code: string | null;
  created_at: string;
}

export interface ReviewSummaryItem {
  id: string;
  project_name: string;
  review_type: ReviewType;
  python_version: string | null;
  archive_filename: string | null;
  files_total: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  total_findings: number;
  status: ReviewStatus;
  health_score: number | null;
  error_message: string | null;
  created_at: string;
}

export interface ReviewHistoryResponse {
  total: number;
  page: number;
  page_size: number;
  items: ReviewSummaryItem[];
}

export interface DashboardSummaryResponse {
  total_reviews: number;
  total_files_analyzed: number;
  total_loc_scanned: number;
  total_issues_detected: number;
  severity_distribution: SeverityCounts;
  recent_reviews: ReviewSummaryItem[];
}
