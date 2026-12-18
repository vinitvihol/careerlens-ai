"use client";

import {
  AlertCircle,
  Briefcase,
  Calendar,
  Check,
  ChevronRight,
  MapPin,
  Sparkles,
} from "lucide-react";

import { getCompanyInitials } from "@/components/job-discovery/job-card";
import {
  formatEnumLabel,
  formatPostedDate,
} from "@/components/job-discovery/formatters";
import { Badge } from "@/components/ui/badge";
import { cn } from "cn";
import type { MatchItemResponse } from "@/types/matching";
import { formatSeniorityTier } from "./match-explanation-section";

interface MatchCardProps {
  item: MatchItemResponse;
  rank: number;
  isSelected: boolean;
  onSelect: (jobId: string) => void;
}

function getScoreToneClass(score: number | null): string {
  if (score === null) {
    return "border-border-strong bg-surface-2 text-muted-foreground";
  }
  if (score >= 70) {
    return "border-emerald-500/40 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300";
  }
  if (score >= 45) {
    return "border-primary/40 bg-primary/12 text-primary";
  }
  return "border-amber-500/40 bg-amber-500/12 text-amber-700 dark:text-amber-300";
}

export function MatchCard({
  item,
  rank,
  isSelected,
  onSelect,
}: MatchCardProps) {
  const {
    job,
    overall_score,
    skills,
    score_breakdown,
    data_completeness,
    job_occupation,
    job_seniority,
    explanation_details,
  } = item;
  const initials = getCompanyInitials(job.company);
  const postedLabel = formatPostedDate(job.posted_at);
  const employmentLabel = formatEnumLabel(job.employment_type);
  const experienceLabel = formatEnumLabel(job.experience_level);
  const relatedCount = explanation_details?.related_resume_skills?.length ?? 0;
  const showOccupationScore =
    (score_breakdown.default_weights.occupation ?? 0) > 0 ||
    score_breakdown.occupation_score !== null;
  const showSeniorityScore =
    (score_breakdown.default_weights.seniority ?? 0) > 0 ||
    score_breakdown.seniority_score !== null;

  const totalReq =
    skills.matched_required.length + skills.missing_required.length;
  const visibleMatched = skills.matched_required.slice(0, 4);
  const visibleMissing = skills.missing_required.slice(0, 2);
  const hiddenMissingCount = Math.max(
    0,
    skills.missing_required.length - visibleMissing.length
  );

  return (
    <button
      type="button"
      onClick={() => onSelect(job.id)}
      aria-pressed={isSelected}
      className={cn(
        "group relative w-full p-4 text-left transition-[background-color,border-color] duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary/50 sm:px-5 sm:py-4.5",
        isSelected
          ? "bg-primary/[0.06]"
          : "bg-transparent hover:bg-surface-2/70"
      )}
    >
      {isSelected && (
        <span
          aria-hidden="true"
          className="optical-rail-active absolute inset-y-3 left-0 w-[2px] rounded-full bg-primary"
        />
      )}

      <div className="flex items-start gap-3.5">
        {/* Rank + Company Monogram */}
        <div className="flex shrink-0 flex-col items-center gap-1 pt-0.5">
          <div
            aria-hidden="true"
            className={cn(
              "flex size-10 items-center justify-center rounded-xl border font-heading text-xs font-semibold tracking-tight transition-colors",
              isSelected
                ? "border-primary/45 bg-primary/12 text-primary"
                : "border-border-strong bg-surface-2 text-muted-foreground group-hover:border-primary/30 group-hover:text-foreground"
            )}
          >
            {initials}
          </div>
          <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
            #{rank}
          </span>
        </div>

        <div className="min-w-0 flex-1 space-y-2.5">
          {/* Header Row */}
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0 space-y-0.5">
              <h3
                className={cn(
                  "truncate font-heading text-[15px] font-semibold tracking-tight transition-colors sm:text-base",
                  isSelected
                    ? "text-primary"
                    : "text-foreground group-hover:text-primary"
                )}
              >
                {job.title}
              </h3>
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <span className="font-medium text-foreground/85">{job.company}</span>
                {job.source_name && (
                  <Badge
                    variant="outline"
                    className="border-border-strong/75 bg-surface-2 px-1.5 py-0 font-mono text-[10px] font-normal uppercase tracking-wider text-muted-foreground"
                  >
                    {job.source_name}
                  </Badge>
                )}
              </div>
            </div>

            {/* Relevance Estimate Badge */}
            <div className="flex shrink-0 items-center gap-2">
              <div
                className={cn(
                  "flex flex-col items-end rounded-xl border px-2.5 py-1 text-right",
                  getScoreToneClass(overall_score)
                )}
              >
                <span className="font-heading text-sm font-semibold tabular-nums leading-tight sm:text-base">
                  {overall_score !== null ? `${overall_score.toFixed(1)}%` : "N/A"}
                </span>
                <span className="font-mono text-[9px] font-medium uppercase tracking-wider opacity-85">
                  Relevance Est.
                </span>
              </div>
              <span
                aria-hidden="true"
                className={cn(
                  "hidden size-7 items-center justify-center rounded-lg border transition-all duration-150 sm:inline-flex",
                  isSelected
                    ? "translate-x-0.5 border-primary/45 bg-primary/15 text-primary"
                    : "border-border/70 bg-surface-2/60 text-muted-foreground group-hover:border-border-strong group-hover:text-foreground"
                )}
              >
                <ChevronRight className="size-3.5" />
              </span>
            </div>
          </div>

          {/* Metadata Signal Strip */}
          <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1 text-xs text-muted-foreground">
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
            {experienceLabel && (
              <span className="inline-flex items-center gap-1.5">
                <Sparkles className="size-3.5 text-[var(--brand-violet)]" />
                <span>{experienceLabel}</span>
              </span>
            )}
            {postedLabel && (
              <span className="inline-flex items-center gap-1 font-mono text-[11px] tabular-nums">
                <Calendar className="size-3 opacity-75" />
                {postedLabel}
              </span>
            )}
          </div>

          {/* JM-3 Occupation & Seniority Badges */}
          {(job_occupation || job_seniority) && (
            <div className="flex flex-wrap items-center gap-1.5">
              {job_occupation && (
                <Badge
                  variant="outline"
                  className={cn(
                    "px-2 py-0 font-mono text-[10px] font-medium",
                    job_occupation.is_uncertain
                      ? "border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300"
                      : "border-primary/30 bg-primary/8 text-primary"
                  )}
                >
                  {job_occupation.is_uncertain
                    ? "Role: Uncertain"
                    : job_occupation.role_family}
                </Badge>
              )}
              {job_seniority && (
                <Badge
                  variant="outline"
                  className={cn(
                    "px-2 py-0 font-mono text-[10px] font-medium",
                    job_seniority.tier === "unknown" || job_seniority.is_uncertain
                      ? "border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300"
                      : "border-border-strong bg-surface-2 text-foreground/90"
                  )}
                >
                  Seniority:{" "}
                  {job_seniority.tier === "unknown" || job_seniority.is_uncertain
                    ? "Unknown"
                    : formatSeniorityTier(job_seniority.tier)}
                </Badge>
              )}
            </div>
          )}

          {/* Component Score Micro-Strip */}
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[11px] tabular-nums text-muted-foreground">
            <span>
              Skills:{" "}
              <strong className="font-medium text-foreground">
                {score_breakdown.skill_score !== null
                  ? `${score_breakdown.skill_score.toFixed(0)}%`
                  : "N/A"}
              </strong>
              {totalReq > 0 && ` (${skills.matched_required.length}/${totalReq} req)`}
            </span>
            <span>·</span>
            <span>
              Semantic:{" "}
              <strong className="font-medium text-foreground">
                {score_breakdown.semantic_score !== null
                  ? `${score_breakdown.semantic_score.toFixed(0)}%`
                  : "Unavailable"}
              </strong>
            </span>
            <span>·</span>
            <span>
              BM25:{" "}
              <strong className="font-medium text-foreground">
                {score_breakdown.keyword_score !== null
                  ? `${score_breakdown.keyword_score.toFixed(0)}%`
                  : "N/A"}
              </strong>
            </span>
            {showOccupationScore && (
              <>
                <span>·</span>
                <span>
                  Role:{" "}
                  <strong className="font-medium text-foreground">
                    {score_breakdown.occupation_score !== null
                      ? `${score_breakdown.occupation_score.toFixed(0)}%`
                      : "Uncertain"}
                  </strong>
                </span>
              </>
            )}
            {showSeniorityScore && (
              <>
                <span>·</span>
                <span>
                  Seniority:{" "}
                  <strong className="font-medium text-foreground">
                    {score_breakdown.seniority_score !== null
                      ? `${score_breakdown.seniority_score.toFixed(0)}%`
                      : "Unknown"}
                  </strong>
                </span>
              </>
            )}
            {!data_completeness.semantic_used && (
              <Badge
                variant="outline"
                className="border-amber-500/35 bg-amber-500/10 px-1.5 py-0 font-mono text-[9px] uppercase tracking-wider text-amber-700 dark:text-amber-300"
              >
                No Semantic
              </Badge>
            )}
          </div>

          {/* Matched & Missing Skill Evidence */}
          {(visibleMatched.length > 0 ||
            visibleMissing.length > 0 ||
            relatedCount > 0) && (
            <ul
              aria-label="Skill match preview"
              className="flex flex-wrap items-center gap-1.5 pt-0.5"
            >
              {visibleMatched.map((skill) => (
                <li
                  key={`m-${skill}`}
                  className="inline-flex items-center gap-1 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300"
                >
                  <Check className="size-3" />
                  {skill}
                </li>
              ))}
              {visibleMissing.map((skill) => (
                <li
                  key={`x-${skill}`}
                  className="inline-flex items-center gap-1 rounded-md border border-border-strong bg-surface-2 px-2 py-0.5 text-[11px] text-muted-foreground"
                >
                  <AlertCircle className="size-2.5 text-amber-600 dark:text-amber-400" />
                  {skill}
                </li>
              ))}
              {hiddenMissingCount > 0 && (
                <li className="px-1 font-mono text-[11px] tabular-nums text-muted-foreground">
                  +{hiddenMissingCount} missing
                </li>
              )}
              {relatedCount > 0 && (
                <li className="inline-flex items-center rounded-md border border-[var(--brand-cyan)]/35 bg-[var(--brand-cyan)]/[0.08] px-2 py-0.5 font-mono text-[10px] text-[var(--brand-cyan)]">
                  {relatedCount} related (advisory)
                </li>
              )}
            </ul>
          )}
        </div>
      </div>
    </button>
  );
}
