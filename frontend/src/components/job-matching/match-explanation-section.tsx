"use client";

import {
  AlertTriangle,
  Briefcase,
  Compass,
  Info,
  Layers,
  ShieldAlert,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "cn";
import type {
  MatchDetailResponse,
  OccupationSummary,
  SenioritySummary,
  SeniorityTier,
} from "@/types/matching";

interface MatchExplanationSectionProps {
  detail: MatchDetailResponse;
}

const SENIORITY_LABELS: Record<SeniorityTier, string> = {
  intern: "Intern",
  entry: "Entry",
  mid: "Mid",
  senior: "Senior",
  lead_staff: "Lead / Staff",
  unknown: "Unknown",
};

export function formatSeniorityTier(tier: SeniorityTier | undefined): string {
  if (!tier) return "Unknown";
  return SENIORITY_LABELS[tier] ?? "Unknown";
}

function formatExplicitYears(summary: SenioritySummary): string | null {
  if (summary.years_min === null && summary.years_max === null) {
    return null;
  }
  if (summary.years_min !== null && summary.years_max !== null) {
    if (summary.years_min === summary.years_max) {
      return `${summary.years_min} yrs`;
    }
    return `${summary.years_min}–${summary.years_max} yrs`;
  }
  if (summary.years_min !== null) {
    return `${summary.years_min}+ yrs`;
  }
  return `Up to ${summary.years_max} yrs`;
}

function OccupationSummaryBlock({
  label,
  summary,
}: {
  label: string;
  summary: OccupationSummary | null;
}) {
  if (!summary) {
    return (
      <div className="space-y-1 rounded-lg border border-border/80 bg-card/60 p-2.5">
        <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
          {label}
        </span>
        <p className="text-xs font-medium text-muted-foreground">Not evaluated</p>
      </div>
    );
  }

  return (
    <div className="space-y-1.5 rounded-lg border border-border/80 bg-card/60 p-2.5">
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
          {label}
        </span>
        <div className="flex items-center gap-1">
          {summary.is_uncertain && (
            <Badge
              variant="outline"
              className="border-amber-500/40 bg-amber-500/10 px-1.5 py-0 font-mono text-[9px] uppercase tracking-wider text-amber-800 dark:text-amber-300"
            >
              Uncertain
            </Badge>
          )}
          <Badge
            variant="outline"
            className="border-border-strong bg-surface-2 px-1.5 py-0 font-mono text-[9px] uppercase tracking-wider text-muted-foreground"
          >
            {summary.confidence} conf.
          </Badge>
        </div>
      </div>

      <p className="text-xs font-semibold text-foreground">{summary.role_family}</p>

      {summary.secondary_role_family && (
        <p className="text-[11px] text-muted-foreground">
          Secondary:{" "}
          <span className="font-medium text-foreground/85">
            {summary.secondary_role_family}
          </span>
        </p>
      )}

      {summary.is_uncertain && summary.uncertainty_reason && (
        <p className="text-[11px] leading-snug text-amber-800 dark:text-amber-300">
          {summary.uncertainty_reason}
        </p>
      )}
    </div>
  );
}

function SenioritySummaryBlock({
  label,
  summary,
}: {
  label: string;
  summary: SenioritySummary | null;
}) {
  if (!summary) {
    return (
      <div className="space-y-1 rounded-lg border border-border/80 bg-card/60 p-2.5">
        <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
          {label}
        </span>
        <p className="text-xs font-medium text-muted-foreground">Not evaluated</p>
      </div>
    );
  }

  const isUnknown = summary.tier === "unknown" || summary.is_uncertain;
  const yearsText = formatExplicitYears(summary);

  return (
    <div className="space-y-1.5 rounded-lg border border-border/80 bg-card/60 p-2.5">
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
          {label}
        </span>
        <div className="flex items-center gap-1">
          {isUnknown && (
            <Badge
              variant="outline"
              className="border-amber-500/40 bg-amber-500/10 px-1.5 py-0 font-mono text-[9px] uppercase tracking-wider text-amber-800 dark:text-amber-300"
            >
              Unknown
            </Badge>
          )}
          <Badge
            variant="outline"
            className="border-border-strong bg-surface-2 px-1.5 py-0 font-mono text-[9px] uppercase tracking-wider text-muted-foreground"
          >
            {summary.confidence} conf.
          </Badge>
        </div>
      </div>

      <div className="flex flex-wrap items-baseline gap-2">
        <p
          className={cn(
            "text-xs font-semibold",
            isUnknown ? "text-amber-800 dark:text-amber-300" : "text-foreground"
          )}
        >
          {formatSeniorityTier(summary.tier)}
        </p>
        {yearsText && (
          <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
            ({yearsText})
          </span>
        )}
      </div>

      {isUnknown && summary.uncertainty_reason && (
        <p className="text-[11px] leading-snug text-amber-800 dark:text-amber-300">
          {summary.uncertainty_reason}
        </p>
      )}
    </div>
  );
}

export function MatchExplanationSection({ detail }: MatchExplanationSectionProps) {
  const { match } = detail;
  const { score_breakdown, data_completeness, explanation_details } = match;
  const hasAlignmentSection = Boolean(
    match.job_occupation ||
      detail.resume_occupation ||
      match.job_seniority ||
      detail.resume_seniority
  );
  const relatedSkills = explanation_details?.related_resume_skills ?? [];
  const uncertainties = explanation_details?.uncertainties_and_gaps ?? [];

  return (
    <>
      {/* JM-3 Occupation & Seniority Alignment */}
      {hasAlignmentSection && (
        <div className="space-y-4 p-5 sm:p-6">
          <div className="flex items-center gap-2">
            <Layers className="size-3.5 text-primary" />
            <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              Occupation & Seniority Alignment
            </h3>
          </div>

          {(match.job_occupation || detail.resume_occupation) && (
            <div className="space-y-2.5 rounded-xl border border-border bg-surface-2/55 p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-foreground">
                  <Briefcase className="size-3.5 text-[var(--brand-cyan)]" />
                  Role Family (ESCO / O*NET)
                </span>
                <Badge
                  variant="outline"
                  className={cn(
                    "font-mono text-[10px] tabular-nums",
                    score_breakdown.occupation_score !== null
                      ? "border-primary/35 bg-primary/10 text-primary"
                      : "border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300"
                  )}
                >
                  {score_breakdown.occupation_score !== null
                    ? `${score_breakdown.occupation_score.toFixed(1)}% Alignment`
                    : "Uncertain · Not Scored"}
                </Badge>
              </div>
              <div className="grid gap-2.5 sm:grid-cols-2">
                <OccupationSummaryBlock
                  label="Resume Profile"
                  summary={detail.resume_occupation}
                />
                <OccupationSummaryBlock
                  label="Target Job"
                  summary={match.job_occupation}
                />
              </div>
            </div>
          )}

          {(match.job_seniority || detail.resume_seniority) && (
            <div className="space-y-2.5 rounded-xl border border-border bg-surface-2/55 p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-foreground">
                  <Layers className="size-3.5 text-[var(--brand-violet)]" />
                  Seniority Tier Fit
                </span>
                <Badge
                  variant="outline"
                  className={cn(
                    "font-mono text-[10px] tabular-nums",
                    score_breakdown.seniority_score !== null
                      ? "border-primary/35 bg-primary/10 text-primary"
                      : "border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300"
                  )}
                >
                  {score_breakdown.seniority_score !== null
                    ? `${score_breakdown.seniority_score.toFixed(1)}% Fit`
                    : "Unknown · Not Scored"}
                </Badge>
              </div>
              <div className="grid gap-2.5 sm:grid-cols-2">
                <SenioritySummaryBlock
                  label="Resume Seniority"
                  summary={detail.resume_seniority}
                />
                <SenioritySummaryBlock
                  label="Job Seniority"
                  summary={match.job_seniority}
                />
              </div>
            </div>
          )}
        </div>
      )}

      {/* Advisory Related Skills (Strict 0% Exact Match Separation) */}
      {relatedSkills.length > 0 && (
        <div className="space-y-3 p-5 sm:p-6">
          <div className="rounded-xl border border-[var(--brand-cyan)]/35 bg-[var(--brand-cyan)]/[0.06] p-3.5 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Compass className="size-4 text-[var(--brand-cyan)]" />
                <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-foreground">
                  Advisory Related Skills
                </h3>
              </div>
              <Badge
                variant="outline"
                className="border-border-strong bg-card font-mono text-[9px] uppercase tracking-wider text-muted-foreground"
              >
                0% Exact Match Credit
              </Badge>
            </div>
            <p className="text-[11px] leading-relaxed text-muted-foreground">
              These resume skills are domain-adjacent to missing required skills for
              review context only. They are never counted as exact skill matches.
            </p>
            <ul className="space-y-2">
              {relatedSkills.map((rel) => (
                <li
                  key={`${rel.missing_required}|${rel.related_in_resume}`}
                  className="rounded-lg border border-border/80 bg-card/75 px-3 py-2 text-xs"
                >
                  <div className="flex flex-wrap items-center gap-1.5 font-medium text-foreground">
                    <span className="text-amber-800 dark:text-amber-300">
                      Missing: {rel.missing_required}
                    </span>
                    <span className="text-muted-foreground">→</span>
                    <span className="text-[var(--brand-cyan)]">
                      Resume has: {rel.related_in_resume}
                    </span>
                  </div>
                  <p className="mt-0.5 text-[11px] text-muted-foreground">{rel.note}</p>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Uncertainties & Evidence Gaps */}
      {uncertainties.length > 0 && (
        <div className="space-y-2.5 p-5 sm:p-6">
          <div className="rounded-xl border border-amber-500/35 bg-amber-500/[0.07] p-3.5 space-y-2">
            <div className="flex items-center gap-2 text-amber-800 dark:text-amber-300">
              <ShieldAlert className="size-4 shrink-0" />
              <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em]">
                Uncertainties & Evidence Limitations
              </h3>
            </div>
            <ul className="space-y-1.5 text-xs leading-relaxed text-amber-900/90 dark:text-amber-200/90">
              {uncertainties.map((gap, index) => (
                <li key={index} className="flex items-start gap-2">
                  <AlertTriangle className="mt-0.5 size-3 shrink-0 opacity-80" />
                  <span>{gap}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Recommendation Explanation & Data Completeness */}
      <div className="space-y-3 p-5 sm:p-6">
        <div className="flex items-center gap-2">
          <Info className="size-3.5 text-primary" />
          <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
            How This Relevance Estimate Was Produced
          </h3>
        </div>

        {explanation_details?.summary && (
          <p className="rounded-lg border border-border/80 bg-surface-2/60 px-3 py-2 text-xs font-medium text-foreground">
            {explanation_details.summary}
          </p>
        )}

        <ul className="space-y-1.5 text-xs leading-relaxed text-foreground/90">
          {match.explanation.map((line, index) => (
            <li key={index} className="flex items-start gap-2">
              <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-primary" />
              <span>{line}</span>
            </li>
          ))}
        </ul>

        <div className="rounded-xl border border-border bg-surface-2/55 p-3 font-mono text-[10px] leading-relaxed text-muted-foreground">
          <p>
            Required Source: {data_completeness.required_skills_source} · Experience
            Metadata: {data_completeness.has_experience_level ? "Provided" : "Missing"}
          </p>
          <p>
            Engine: {detail.scoring_version} · Taxonomy:{" "}
            {detail.skill_taxonomy_version} · Keyword: {detail.keyword_engine}
          </p>
        </div>

        <p className="text-[11px] leading-relaxed text-muted-foreground">
          {detail.methodology} Estimated job-relevance rankings are transparent decision
          aids only — never an ATS pass rate or hiring probability.
        </p>
      </div>
    </>
  );
}
