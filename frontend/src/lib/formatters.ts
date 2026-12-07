import type { ReviewSummaryItem } from "@/types/review";

/** Format an ISO timestamp concisely for Dashboard and Review History tables. */
export function formatReviewDate(isoDate: string): string {
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) return isoDate;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(date);
}

/** Return the highest-severity summary badge info for a review row. */
export function getLeadFindingBadge(review: ReviewSummaryItem): {
  label: string;
  variant: "error" | "warning" | "info" | "success" | "neutral";
  othersCount: number;
} {
  const total = review.total_findings;
  if (total === 0) {
    return { label: "0 issues", variant: "success", othersCount: 0 };
  }
  if (review.critical_count > 0) {
    return {
      label: `${review.critical_count} critical`,
      variant: "error",
      othersCount: total - review.critical_count,
    };
  }
  if (review.high_count > 0) {
    return {
      label: `${review.high_count} high`,
      variant: "warning",
      othersCount: total - review.high_count,
    };
  }
  if (review.medium_count > 0) {
    return {
      label: `${review.medium_count} medium`,
      variant: "info",
      othersCount: total - review.medium_count,
    };
  }
  return {
    label: `${review.low_count} low`,
    variant: "neutral",
    othersCount: 0,
  };
}
