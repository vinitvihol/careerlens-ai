"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Briefcase,
  Calendar,
  Check,
  ChevronDown,
  ExternalLink,
  MapPin,
  RefreshCw,
  Sparkles,
  X,
} from "lucide-react";

import {
  formatEnumLabel,
  formatPostedDate,
  getSourceAttributionText,
  isSafeHttpUrl,
} from "@/components/job-discovery/formatters";
import { getCompanyInitials } from "@/components/job-discovery/job-card";
import { OpticalAperture, OpticalRingMeter } from "@/components/motion";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { ApiClientError, fetchMatchDetail } from "@/lib/api-client";
import { cn } from "cn";
import type {
  MatchDetailResponse,
  MatchingEngineVersion,
} from "@/types/matching";
import { MatchExplanationSection } from "./match-explanation-section";
import { SignalBreakdownPanel } from "./signal-breakdown-panel";

interface MatchDetailPanelProps {
  jobId: string | null;
  resumeId: string | null;
  token: string | null;
  engineVersion: MatchingEngineVersion;
  includeSemantic: boolean;
  totalMatchedCount?: number;
  onUnauthorized: () => void;
  onClose: () => void;
}

interface MatchDetailBodyProps {
  detail: MatchDetailResponse | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onClose: () => void;
}

function SkillGroupList({
  title,
  items,
  tone,
  emptyLabel,
}: {
  title: string;
  items: string[];
  tone: "matched" | "missing" | "preferred-matched" | "preferred-missing";
  emptyLabel: string;
}) {
  const pillClass =
    tone === "matched"
      ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
      : tone === "missing"
        ? "border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300"
        : tone === "preferred-matched"
          ? "border-primary/35 bg-primary/10 text-primary"
          : "border-border-strong bg-surface-2 text-muted-foreground";

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <h4 className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
          {title}
        </h4>
        <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
          {items.length}
        </span>
      </div>
      {items.length === 0 ? (
        <p className="text-xs text-muted-foreground">{emptyLabel}</p>
      ) : (
        <ul className="flex flex-wrap gap-1.5">
          {items.map((skill) => (
            <li
              key={skill}
              className={cn(
                "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium",
                pillClass
              )}
            >
              {(tone === "matched" || tone === "preferred-matched") && (
                <Check className="size-3" />
              )}
              {tone === "missing" && <AlertTriangle className="size-3" />}
              <span>{skill}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function MatchDetailBody({
  detail,
  loading,
  error,
  onRetry,
  onClose,
}: MatchDetailBodyProps) {
  const [showResumeSkills, setShowResumeSkills] = useState(false);

  if (loading) {
    return (
      <div
        className="space-y-5 p-5 sm:p-6"
        aria-label="Loading match analysis"
        aria-busy="true"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-1 items-center gap-3">
            <OpticalAperture size="sm" variant="scanning" />
            <div className="flex-1 space-y-2">
              <div className="optical-shimmer h-5 w-3/4 rounded bg-surface-2" />
              <div className="optical-shimmer h-3.5 w-1/2 rounded bg-surface-2" />
            </div>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={onClose}
            aria-label="Close match dossier"
          >
            <X className="size-4" />
          </Button>
        </div>

        <div className="optical-shimmer h-32 rounded-2xl bg-surface-2" />
        <div className="space-y-2.5">
          <div className="optical-shimmer h-16 rounded-xl bg-surface-2" />
          <div className="optical-shimmer h-16 rounded-xl bg-surface-2" />
          <div className="optical-shimmer h-16 rounded-xl bg-surface-2" />
        </div>
        <div className="optical-shimmer h-28 rounded-xl bg-surface-2" />
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="space-y-4 p-5 sm:p-6">
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-2 text-sm font-medium text-destructive">
            <AlertCircle className="size-4" />
            Unable to load match analysis
          </span>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={onClose}
            aria-label="Close match dossier"
          >
            <X className="size-4" />
          </Button>
        </div>
        <p className="text-sm leading-relaxed text-muted-foreground">
          {error ?? "Match explanation could not be retrieved."}
        </p>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRetry}
            className="gap-1.5"
          >
            <RefreshCw className="size-3.5" />
            Retry
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>
            Dismiss
          </Button>
        </div>
      </div>
    );
  }

  const { match } = detail;
  const { job, overall_score, score_breakdown, skills } = match;
  const initials = getCompanyInitials(job.company);
  const postedLabel = formatPostedDate(job.posted_at);
  const employmentLabel = formatEnumLabel(job.employment_type);
  const experienceLabel = formatEnumLabel(job.experience_level);
  const safeExternalUrl = isSafeHttpUrl(job.source_url) ? job.source_url : null;
  const attributionText = getSourceAttributionText(job.source_name);

  const isJm3Detail =
    detail.scoring_version.startsWith("jm3") ||
    score_breakdown.default_weights.occupation > 0 ||
    match.job_occupation !== null;

  const hasPreferredSection =
    detail.job_preferred_skills.length > 0 ||
    skills.matched_preferred.length > 0 ||
    skills.missing_preferred.length > 0;

  return (
    <div className="divide-y divide-border/80">
      {/* Header */}
      <div className="space-y-3.5 p-5 sm:p-6">
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-start gap-3">
            <span
              aria-hidden="true"
              className="mt-0.5 flex size-10 shrink-0 items-center justify-center rounded-xl border border-primary/35 bg-primary/10 font-heading text-xs font-semibold text-primary"
            >
              {initials}
            </span>
            <div className="min-w-0 space-y-1">
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-primary">
                Match Breakdown Dossier · {isJm3Detail ? "JM-3 Stage 3" : "JM-1"}
              </p>
              <h2 className="break-words font-heading text-lg font-semibold leading-snug tracking-tight text-foreground">
                {job.title}
              </h2>
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <span className="font-medium text-foreground/90">{job.company}</span>
                {job.source_name && (
                  <Badge
                    variant="outline"
                    className="border-border-strong bg-surface-2 px-1.5 py-0 font-mono text-[10px] uppercase tracking-wider text-muted-foreground"
                  >
                    {job.source_name}
                  </Badge>
                )}
              </div>
            </div>
          </div>

          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={onClose}
            aria-label="Close match dossier"
            className="hidden lg:inline-flex"
          >
            <X className="size-4" />
          </Button>
        </div>

        {/* Metadata Strip */}
        <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1.5 text-xs text-muted-foreground">
          {job.location && (
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="size-3.5 text-[var(--brand-cyan)]" />
              <span>{job.location}</span>
            </span>
          )}
          {employmentLabel && (
            <span className="inline-flex items-center gap-1.5">
              <Briefcase className="size-3.5 text-primary" />
              <span>{employmentLabel}</span>
            </span>
          )}
          <span className="inline-flex items-center gap-1.5">
            <Sparkles className="size-3.5 text-[var(--brand-violet)]" />
            <span>{experienceLabel ?? "Experience not specified"}</span>
          </span>
          {postedLabel && (
            <span className="inline-flex items-center gap-1 font-mono text-[11px] tabular-nums">
              <Calendar className="size-3" />
              {postedLabel}
            </span>
          )}
        </div>

        {(safeExternalUrl || attributionText) && (
          <div className="space-y-1.5">
            {safeExternalUrl && (
              <div>
                <a
                  href={safeExternalUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={cn(
                    buttonVariants({ variant: "outline", size: "sm" }),
                    "h-8 gap-1.5 border-border-strong bg-surface-2 text-xs hover:bg-surface-3"
                  )}
                >
                  Open original posting
                  <ExternalLink className="size-3" />
                </a>
              </div>
            )}
            {attributionText && (
              <p className="text-[11px] leading-relaxed text-muted-foreground">
                {attributionText}
              </p>
            )}
          </div>
        )}
      </div>

      {/* Estimated Relevance Ranking Hero */}
      <div className="space-y-4 p-5 sm:p-6">
        <div className="flex flex-col items-center gap-4 rounded-2xl border border-border-strong/75 bg-surface-2/60 p-4 sm:flex-row sm:items-center">
          {overall_score !== null ? (
            <OpticalRingMeter
              value={Math.round(overall_score)}
              size={120}
              strokeWidth={6}
              sublabel="Relevance"
              ariaLabel={`Estimated job relevance ${overall_score.toFixed(1)} percent`}
              className="shrink-0"
            />
          ) : (
            <div className="flex size-24 shrink-0 flex-col items-center justify-center rounded-full border border-dashed border-border-strong bg-card text-center">
              <span className="font-heading text-base font-semibold text-muted-foreground">
                N/A
              </span>
              <span className="font-mono text-[9px] uppercase tracking-wider text-muted-foreground">
                Insufficient Data
              </span>
            </div>
          )}

          <div className="min-w-0 flex-1 space-y-1.5 text-center sm:text-left">
            <div className="flex flex-wrap items-center justify-center gap-2 sm:justify-start">
              <span className="font-heading text-sm font-semibold text-foreground">
                {overall_score !== null
                  ? `Estimated Relevance: ${overall_score.toFixed(1)}%`
                  : "Insufficient Evidence for Score"}
              </span>
              {detail.degraded_mode && (
                <Badge
                  variant="outline"
                  className="border-amber-500/40 bg-amber-500/10 font-mono text-[10px] uppercase tracking-wider text-amber-800 dark:text-amber-300"
                >
                  Degraded Mode
                </Badge>
              )}
            </div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              {isJm3Detail
                ? "Combines ESCO/O*NET skill matching, local semantic embeddings, BM25 keyword overlap, occupation fit, and seniority evidence into an estimated job-relevance ranking — not an ATS score or hiring probability."
                : "Combines canonical skill coverage, local semantic embeddings, and BM25 keyword overlap into an estimated job-relevance ranking — not an ATS score or hiring probability."}
            </p>
          </div>
        </div>

        <SignalBreakdownPanel
          scoreBreakdown={score_breakdown}
          skills={skills}
          explanationDetails={match.explanation_details}
          semanticState={detail.semantic_state}
          keywordEngine={detail.keyword_engine}
          degradedReason={detail.degraded_reason}
        />
      </div>

      {/* Exact Skill Evidence Matrix */}
      <div className="space-y-4 p-5 sm:p-6">
        <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
          Exact Skill Evidence Analysis
        </h3>

        <SkillGroupList
          title="Matched Required Skills"
          items={skills.matched_required}
          tone="matched"
          emptyLabel={
            detail.job_required_skills.length === 0
              ? "This job listing provided no explicit required skills."
              : "None of the required skills were explicitly found on this resume."
          }
        />

        <SkillGroupList
          title="Missing Required Skills"
          items={skills.missing_required}
          tone="missing"
          emptyLabel={
            detail.job_required_skills.length === 0
              ? "No required skill gaps detected because the listing omitted structured requirements."
              : "All explicit required skills were detected on this resume."
          }
        />

        {hasPreferredSection ? (
          <div className="space-y-3 border-t border-border/70 pt-3">
            <SkillGroupList
              title="Matched Preferred Skills"
              items={skills.matched_preferred}
              tone="preferred-matched"
              emptyLabel="No preferred skills matched from the listing."
            />
            <SkillGroupList
              title="Missing Preferred Skills"
              items={skills.missing_preferred}
              tone="preferred-missing"
              emptyLabel="All extracted preferred skills were matched."
            />
          </div>
        ) : (
          <p className="border-t border-border/70 pt-3 text-xs text-muted-foreground">
            Preferred / Nice-to-Have skills: Not explicitly separated in this job
            description.
          </p>
        )}

        {/* Collapsible Resume Skills (canonical skill names only; zero PII/raw text) */}
        <div className="border-t border-border/70 pt-3">
          <button
            type="button"
            aria-expanded={showResumeSkills}
            onClick={() => setShowResumeSkills((prev) => !prev)}
            className="flex w-full items-center justify-between text-xs font-medium text-foreground hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
          >
            <span>
              Resume Skills Detected ({detail.resume_skills_detected.length})
            </span>
            <ChevronDown
              className={cn(
                "size-3.5 transition-transform duration-200",
                showResumeSkills && "rotate-180"
              )}
            />
          </button>
          {showResumeSkills && (
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {detail.resume_skills_detected.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  No canonical technical skills detected on the selected resume.
                </p>
              ) : (
                detail.resume_skills_detected.map((skill) => (
                  <span
                    key={skill}
                    className="rounded-md border border-border bg-surface-2 px-2 py-0.5 text-[11px] text-foreground/90"
                  >
                    {skill}
                  </span>
                ))
              )}
            </div>
          )}
        </div>
      </div>

      {/* Occupation/Seniority Alignment, Advisory Related Skills, Uncertainties & Rationale */}
      <MatchExplanationSection detail={detail} />
    </div>
  );
}

export function MatchDetailPanel({
  jobId,
  resumeId,
  token,
  engineVersion,
  includeSemantic,
  totalMatchedCount,
  onUnauthorized,
  onClose,
}: MatchDetailPanelProps) {
  const [retryNonce, setRetryNonce] = useState(0);
  const [fetchState, setFetchState] = useState<{
    resolvedKey: string | null;
    detail: MatchDetailResponse | null;
    error: string | null;
  }>({
    resolvedKey: null,
    detail: null,
    error: null,
  });

  const currentKey =
    jobId && resumeId && token
      ? `${jobId}|${resumeId}|${engineVersion}|${includeSemantic}|${retryNonce}`
      : null;

  useEffect(() => {
    if (!jobId) return;
    const isMobileViewport =
      typeof window !== "undefined" &&
      window.matchMedia("(max-width: 1023px)").matches;
    const previousOverflow = document.body.style.overflow;
    if (isMobileViewport) {
      document.body.style.overflow = "hidden";
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      if (isMobileViewport) {
        document.body.style.overflow = previousOverflow;
      }
    };
  }, [jobId, onClose]);

  useEffect(() => {
    if (!jobId || !resumeId || !token || !currentKey) return;

    const controller = new AbortController();
    let active = true;
    const keyForCall = currentKey;

    fetchMatchDetail(jobId, resumeId, token, {
      includeSemantic,
      engineVersion,
      signal: controller.signal,
    })
      .then((data) => {
        if (!active) return;
        setFetchState({
          resolvedKey: keyForCall,
          detail: data,
          error: null,
        });
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        if (err instanceof ApiClientError && err.statusCode === 401) {
          onUnauthorized();
          return;
        }
        setFetchState({
          resolvedKey: keyForCall,
          detail: null,
          error:
            err instanceof ApiClientError
              ? err.message
              : "Unable to load match explanation.",
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [
    jobId,
    resumeId,
    token,
    engineVersion,
    includeSemantic,
    currentKey,
    onUnauthorized,
  ]);

  useEffect(() => {
    if (!jobId || !resumeId || !token) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);

    const isMobileViewport =
      typeof window !== "undefined" &&
      window.matchMedia("(max-width: 1023px)").matches;
    const previousOverflow = document.body.style.overflow;
    if (isMobileViewport) {
      document.body.style.overflow = "hidden";
    }

    return () => {
      window.removeEventListener("keydown", onKeyDown);
      if (isMobileViewport) {
        document.body.style.overflow = previousOverflow;
      }
    };
  }, [jobId, resumeId, token, onClose]);

  if (!jobId || !resumeId || !token) {
    return (
      <div className="surface-optical hidden min-h-[380px] flex-col items-center justify-center rounded-2xl border border-dashed border-border-strong/80 bg-card/60 p-8 text-center lg:flex">
        <OpticalAperture size="lg" variant="ambient" className="mb-4" />
        <p className="font-heading text-base font-semibold text-foreground">
          Match Dossier Ready
        </p>
        <p className="mt-1.5 max-w-xs text-xs leading-relaxed text-muted-foreground">
          {totalMatchedCount && totalMatchedCount > 0
            ? `Select any of the ${totalMatchedCount} ranked matches to inspect required/preferred skill evidence, signal weights, and full rationale.`
            : "Select a ranked opportunity to inspect component weights, skill gaps, and transparent matching evidence."}
        </p>
      </div>
    );
  }

  const loading = fetchState.resolvedKey !== currentKey;
  const detail = loading ? null : fetchState.detail;
  const error = loading ? null : fetchState.error;
  const handleRetry = () => setRetryNonce((c) => c + 1);
  const bodyKey = `${jobId}|${resumeId}|${engineVersion}`;

  const mobileSheet = (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center sm:items-center sm:justify-end lg:hidden"
      role="dialog"
      aria-modal="true"
      aria-label="Job match analysis"
    >
      <div
        className="optical-drawer-backdrop fixed inset-0 bg-black/70 backdrop-blur-xs"
        onClick={onClose}
      />
      <aside className="optical-sheet-in relative z-10 flex max-h-[88vh] w-full flex-col overflow-hidden rounded-t-2xl border border-border-strong bg-card shadow-2xl sm:h-full sm:max-h-full sm:max-w-xl sm:rounded-l-2xl sm:rounded-tr-none">
        <div className="flex shrink-0 items-center justify-between border-b border-border/80 bg-surface-2 px-4 py-3">
          <button
            type="button"
            onClick={onClose}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
          >
            <ArrowLeft className="size-3.5" />
            Back to ranked matches
          </button>
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            onClick={onClose}
            aria-label="Close match dossier sheet"
          >
            <X className="size-4" />
          </Button>
        </div>
        <div className="flex-1 overflow-y-auto">
          <MatchDetailBody
            key={`mobile-${bodyKey}`}
            detail={detail}
            loading={loading}
            error={error}
            onRetry={handleRetry}
            onClose={onClose}
          />
        </div>
      </aside>
    </div>
  );

  return (
    <>
      <aside
        aria-label="Selected match analysis"
        className="surface-optical hidden rounded-2xl border border-border-strong/75 bg-card lg:sticky lg:top-20 lg:block lg:max-h-[calc(100vh-6.5rem)] lg:overflow-y-auto"
      >
        <MatchDetailBody
          key={`desktop-${bodyKey}`}
          detail={detail}
          loading={loading}
          error={error}
          onRetry={handleRetry}
          onClose={onClose}
        />
      </aside>

      {typeof document !== "undefined"
        ? createPortal(mobileSheet, document.body)
        : mobileSheet}
    </>
  );
}
