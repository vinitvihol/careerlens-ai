"use client";

import {
  Briefcase,
  Calendar,
  ChevronRight,
  MapPin,
  Sparkles,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "cn";
import type { JobPublicResponse } from "@/types/jobs";
import { formatEnumLabel, formatPostedDate, normalizeSkills } from "./formatters";

interface JobCardProps {
  job: JobPublicResponse;
  isSelected: boolean;
  onSelect: (jobId: string) => void;
}

const MAX_VISIBLE_SKILLS = 5;

export function getCompanyInitials(company: string): string {
  const words = company
    .trim()
    .split(/[\s-]+/)
    .filter(Boolean);
  if (words.length === 0) return "CL";
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return `${words[0][0]}${words[1][0]}`.toUpperCase();
}

export function JobCard({ job, isSelected, onSelect }: JobCardProps) {
  const postedLabel = formatPostedDate(job.posted_at);
  const employmentLabel = formatEnumLabel(job.employment_type);
  const experienceLabel = formatEnumLabel(job.experience_level);
  const skills = normalizeSkills(job.required_skills);
  const visibleSkills = skills.slice(0, MAX_VISIBLE_SKILLS);
  const remainingSkillCount = Math.max(0, skills.length - MAX_VISIBLE_SKILLS);
  const initials = getCompanyInitials(job.company);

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
      {/* Active left optical selection rail */}
      {isSelected && (
        <span
          aria-hidden="true"
          className="optical-rail-active absolute inset-y-3 left-0 w-[2px] rounded-full bg-primary"
        />
      )}

      <div className="flex items-start gap-3.5">
        {/* Company Monogram Emblem */}
        <div
          aria-hidden="true"
          className={cn(
            "mt-0.5 flex size-10 shrink-0 items-center justify-center rounded-xl border font-heading text-xs font-semibold tracking-tight transition-colors",
            isSelected
              ? "border-primary/45 bg-primary/12 text-primary"
              : "border-border-strong bg-surface-2 text-muted-foreground group-hover:border-primary/30 group-hover:text-foreground"
          )}
        >
          {initials}
        </div>

        <div className="min-w-0 flex-1 space-y-2">
          {/* Header Row: Title + Right Telemetry */}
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

            <div className="flex shrink-0 items-center gap-2">
              {postedLabel && (
                <span className="hidden items-center gap-1 font-mono text-[11px] tabular-nums text-muted-foreground sm:inline-flex">
                  <Calendar className="size-3 opacity-75" />
                  {postedLabel}
                </span>
              )}
              <span
                aria-hidden="true"
                className={cn(
                  "inline-flex size-7 items-center justify-center rounded-lg border transition-all duration-150",
                  isSelected
                    ? "border-primary/45 bg-primary/15 text-primary translate-x-0.5"
                    : "border-border/70 bg-surface-2/60 text-muted-foreground group-hover:border-border-strong group-hover:text-foreground"
                )}
              >
                <ChevronRight className="size-3.5" />
              </span>
            </div>
          </div>

          {/* Signal Strip */}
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
              <span className="inline-flex items-center gap-1 font-mono text-[11px] tabular-nums sm:hidden">
                <Calendar className="size-3 opacity-75" />
                {postedLabel}
              </span>
            )}
          </div>

          {/* Optical Precision Skill Chips */}
          {visibleSkills.length > 0 && (
            <ul
              aria-label="Required skills"
              className="flex flex-wrap items-center gap-1.5 pt-0.5"
            >
              {visibleSkills.map((skill) => (
                <li
                  key={skill}
                  className={cn(
                    "inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium leading-snug",
                    isSelected
                      ? "border-primary/30 bg-primary/[0.09] text-foreground"
                      : "border-border-strong/65 bg-surface-2 text-foreground/90"
                  )}
                >
                  {skill}
                </li>
              ))}
              {remainingSkillCount > 0 && (
                <li className="font-mono text-[11px] tabular-nums text-muted-foreground">
                  +{remainingSkillCount} more
                </li>
              )}
            </ul>
          )}
        </div>
      </div>
    </button>
  );
}
