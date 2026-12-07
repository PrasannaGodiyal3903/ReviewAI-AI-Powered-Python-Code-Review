import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  Check,
  CheckCircle2,
  Copy,
  FileCode2,
  Loader2,
  RefreshCw,
  Wand2,
} from "lucide-react";
import { ApiError } from "@/api/client";
import { fetchFindingDetail } from "@/api/findings";
import { CodeViewer } from "@/components/code/CodeViewer";
import { AppShell } from "@/components/layout/AppShell";
import {
  FindingSourceBadge,
  SeverityBadge,
} from "@/components/reviews/ReviewBadges";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { FindingDetailResponse } from "@/types/review";

function formatLinesLabel(start: number, end: number): string {
  return start === end ? `Line ${start}` : `Lines ${start}–${end}`;
}

/** Individual Finding Details screen ("/reviews/:reviewId/findings/:findingId") matching FindingDetails.html. */
export function FindingDetailsPage() {
  const { reviewId, findingId } = useParams<{ reviewId: string; findingId: string }>();

  const [finding, setFinding] = useState<FindingDetailResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    if (!findingId) {
      setIsLoading(false);
      setErrorMessage("Missing finding ID.");
      return;
    }

    const controller = new AbortController();
    let cancelled = false;

    setIsLoading(true);
    setErrorMessage(null);
    setFinding(null);
    setCopied(false);

    fetchFindingDetail(findingId, controller.signal)
      .then((data) => {
        if (!cancelled) {
          setFinding(data);
        }
      })
      .catch((err) => {
        if (cancelled || (err instanceof DOMException && err.name === "AbortError")) {
          return;
        }
        if (err instanceof ApiError) {
          if (err.status === 404) {
            setErrorMessage("Finding not found. It may have been deleted or the ID is incorrect.");
          } else if (err.status === 422) {
            setErrorMessage("Invalid finding ID format.");
          } else {
            setErrorMessage(err.message);
          }
        } else {
          setErrorMessage("Failed to load finding details from ReviewAI backend.");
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
  }, [findingId, refreshKey]);

  const backReviewId = finding?.review_id ?? reviewId;
  const backPath = backReviewId ? `/reviews/${backReviewId}` : "/history";

  async function handleCopyPatch() {
    if (!finding?.suggested_code) return;
    try {
      await navigator.clipboard.writeText(finding.suggested_code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard API unavailable in non-secure contexts; fail quietly without faking success.
      setCopied(false);
    }
  }

  const headerLeft = (
    <div className="flex items-center gap-3 min-w-0">
      <Link
        to={backPath}
        className="inline-flex items-center gap-1.5 text-on-surface-variant hover:text-on-surface transition-colors duration-state-change shrink-0"
      >
        <ArrowLeft className="w-[18px] h-[18px]" aria-hidden="true" />
        <span className="font-label text-label-md">Analysis Results</span>
      </Link>
      <span className="text-outline" aria-hidden="true">
        /
      </span>
      <h1 className="font-headline text-headline-md text-on-surface truncate">
        Finding Details
      </h1>
      {finding?.rule_id && (
        <span className="font-code text-code-sm text-on-surface-variant px-2 py-0.5 rounded bg-surface-container border border-outline-variant shrink-0">
          {finding.rule_id}
        </span>
      )}
    </div>
  );

  const headerActions = finding?.suggested_code ? (
    <Button type="button" variant="primary" size="sm" onClick={() => void handleCopyPatch()}>
      {copied ? (
        <Check className="w-4 h-4" aria-hidden="true" />
      ) : (
        <Wand2 className="w-4 h-4" aria-hidden="true" />
      )}
      <span>{copied ? "Copied patch" : "Copy suggested patch"}</span>
    </Button>
  ) : (
    <Link to={backPath} className={cn(buttonVariants({ variant: "secondary", size: "sm" }))}>
      <ArrowLeft className="w-4 h-4" aria-hidden="true" />
      <span>Back to results</span>
    </Link>
  );

  if (isLoading) {
    return (
      <AppShell title="Finding Details" headerLeft={headerLeft} actions={headerActions}>
        <Card className="p-8 flex items-center justify-center gap-3">
          <Loader2 className="w-5 h-5 text-primary-accent animate-spin" aria-hidden="true" />
          <span className="font-body text-body-md text-on-surface-variant">
            Loading finding details...
          </span>
        </Card>
      </AppShell>
    );
  }

  if (errorMessage || !finding) {
    return (
      <AppShell title="Finding Details" headerLeft={headerLeft} actions={headerActions}>
        <Card className="p-6 flex flex-col gap-4 border-error/60">
          <div className="flex items-center gap-2.5 text-error-text">
            <AlertCircle className="w-5 h-5 shrink-0" aria-hidden="true" />
            <h2 className="font-headline text-headline-md text-on-surface">
              Could not load finding
            </h2>
          </div>
          <p className="font-body text-body-sm text-on-surface-variant">
            {errorMessage ?? "Finding details are unavailable."}
          </p>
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
            <Link to={backPath} className={cn(buttonVariants({ variant: "tertiary", size: "sm" }))}>
              Back to Analysis Results
            </Link>
          </div>
        </Card>
      </AppShell>
    );
  }

  const snippetLines = finding.code_snippet.split("\n");
  const expectedContextStart = Math.max(1, finding.line_start - 2);
  const snippetStartLine =
    expectedContextStart + snippetLines.length - 1 >= finding.line_end
      ? expectedContextStart
      : finding.line_start;

  const hasSuggestedCode = Boolean(finding.suggested_code && finding.suggested_code.trim());

  return (
    <AppShell title="Finding Details" headerLeft={headerLeft} actions={headerActions}>
      {/* Finding Header Card matching FindingDetails.html */}
      <section className="bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <SeverityBadge severity={finding.severity} />
            <FindingSourceBadge source={finding.source} />
            <Badge variant="neutral" className="rounded px-2 py-0.5 text-label-sm capitalize">
              {finding.category}
            </Badge>
            <span className="font-code text-code-sm text-on-surface-variant tabular-nums">
              {finding.cwe_id ? `${finding.cwe_id} · ` : ""}Confidence {finding.confidence}%
            </span>
          </div>

          <div className="inline-flex items-center gap-2 px-3 py-1 rounded bg-surface-container-low border border-outline-variant">
            <FileCode2 className="w-4 h-4 text-primary-accent shrink-0" aria-hidden="true" />
            <span className="font-code text-code-sm text-on-surface tabular-nums">
              {finding.file_path} : {formatLinesLabel(finding.line_start, finding.line_end)}
            </span>
          </div>
        </div>

        <h2 className="font-headline text-headline-lg text-on-surface text-balance">
          {finding.title}
        </h2>
        <p className="font-body text-body-md text-on-surface-variant">{finding.summary}</p>
      </section>

      {/* Original Vulnerable / Flagged Source Snippet */}
      <section className="bg-surface-container border border-outline-variant rounded-lg overflow-hidden">
        <header className="px-4 py-2.5 bg-surface-container-high border-b border-outline-variant flex items-center justify-between gap-2">
          <span className="font-label text-label-md text-on-surface">
            Detected code snippet (original source)
          </span>
          <span className="font-code text-code-sm text-error-text tabular-nums">
            {formatLinesLabel(finding.line_start, finding.line_end)} flagged
          </span>
        </header>

        <CodeViewer
          code={finding.code_snippet}
          startLine={snippetStartLine}
          highlightStart={finding.line_start}
          highlightEnd={finding.line_end}
          highlightTone="error"
        />
      </section>

      {/* Explanation & Impact + Suggested Correction */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
        <article
          className={cn(
            "bg-surface-container border border-outline-variant rounded-lg p-5 flex flex-col gap-4",
            hasSuggestedCode ? "lg:col-span-5" : "lg:col-span-12"
          )}
        >
          <h3 className="font-title text-title-md text-on-surface">Explanation &amp; impact</h3>
          <div className="flex flex-col gap-3 font-body text-body-md text-on-surface-variant text-pretty">
            <p>
              <strong className="text-on-surface font-semibold">Why it fails:</strong>{" "}
              {finding.why_it_fails}
            </p>
            <p>
              <strong className="text-on-surface font-semibold">Production impact:</strong>{" "}
              {finding.production_impact}
            </p>
            <p>
              <strong className="text-on-surface font-semibold">Remediation guidance:</strong>{" "}
              {finding.suggested_fix_title}
            </p>
            {!hasSuggestedCode && (
              <p className="font-body text-body-sm text-on-surface-variant pt-2 border-t border-outline-variant">
                No suggested code patch was generated for this finding. Review the remediation
                guidance above before updating your source file.
              </p>
            )}
          </div>
        </article>

        {hasSuggestedCode && finding.suggested_code && (
          <article className="lg:col-span-7 bg-surface-container border border-outline-variant rounded-lg overflow-hidden flex flex-col">
            <header className="px-4 py-2.5 bg-surface-container-high border-b border-outline-variant flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <CheckCircle2 className="w-[18px] h-[18px] text-success-text shrink-0" aria-hidden="true" />
                <span className="font-title text-title-sm text-on-surface truncate">
                  {finding.suggested_fix_title}
                </span>
                <Badge variant="neutral" className="rounded px-2 py-0.5 text-label-sm shrink-0">
                  Suggested fix (not auto-applied)
                </Badge>
              </div>
              <Button
                type="button"
                variant="icon"
                size="icon"
                aria-label="Copy suggested correction"
                onClick={() => void handleCopyPatch()}
                className="w-7 h-7 shrink-0"
              >
                {copied ? (
                  <Check className="w-4 h-4 text-success-text" aria-hidden="true" />
                ) : (
                  <Copy className="w-4 h-4" aria-hidden="true" />
                )}
              </Button>
            </header>

            <div className="flex-1 bg-surface-container-low">
              <CodeViewer code={finding.suggested_code} startLine={1} />
            </div>
          </article>
        )}
      </section>
    </AppShell>
  );
}
