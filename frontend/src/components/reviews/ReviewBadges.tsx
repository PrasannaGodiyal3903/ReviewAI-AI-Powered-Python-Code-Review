import { Badge } from "@/components/ui/badge";
import type { FindingSource, ReviewStatus, Severity } from "@/types/review";

const SEVERITY_CONFIG: Record<
  Severity,
  { label: string; variant: "error" | "warning" | "info" | "success"; dotClass: string }
> = {
  critical: { label: "Critical", variant: "error", dotClass: "bg-error-text" },
  high: { label: "High", variant: "warning", dotClass: "bg-warning-text" },
  medium: { label: "Medium", variant: "info", dotClass: "bg-info-text" },
  low: { label: "Low", variant: "success", dotClass: "bg-success-text" },
};

const SOURCE_LABELS: Record<FindingSource, { label: string; variant: "neutral" | "info" }> = {
  ast: { label: "Static AST", variant: "neutral" },
  ai: { label: "AI Review", variant: "info" },
  "ast+ai": { label: "AST + AI", variant: "info" },
};

export function SeverityBadge({ severity }: { severity: Severity }) {
  const cfg = SEVERITY_CONFIG[severity] ?? SEVERITY_CONFIG.medium;
  return (
    <Badge variant={cfg.variant} role="status">
      <span className={`w-1.5 h-1.5 rounded-full ${cfg.dotClass}`} aria-hidden="true" />
      <span>{cfg.label}</span>
    </Badge>
  );
}

export function FindingSourceBadge({ source }: { source: FindingSource }) {
  const cfg = SOURCE_LABELS[source] ?? SOURCE_LABELS.ast;
  return (
    <Badge variant={cfg.variant} className="rounded px-2 py-0.5 text-label-sm">
      {cfg.label}
    </Badge>
  );
}

export function ReviewStatusBadge({ status }: { status: ReviewStatus }) {
  if (status === "completed") {
    return (
      <Badge variant="success">
        <span className="w-1.5 h-1.5 rounded-full bg-success-text" aria-hidden="true" />
        <span>Completed</span>
      </Badge>
    );
  }
  if (status === "failed") {
    return (
      <Badge variant="error">
        <span className="w-1.5 h-1.5 rounded-full bg-error-text" aria-hidden="true" />
        <span>Failed</span>
      </Badge>
    );
  }
  return (
    <Badge variant="info">
      <span className="w-1.5 h-1.5 rounded-full bg-info-text animate-pulse" aria-hidden="true" />
      <span>{status === "processing" ? "Processing" : "Pending"}</span>
    </Badge>
  );
}
