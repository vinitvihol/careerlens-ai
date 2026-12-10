"use client";

import { Briefcase, Calendar, ChevronRight, MapPin, Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "cn";
import type { JobPublicResponse } from "@/types/jobs";
import { formatEnumLabel, formatPostedDate, normalizeSkills } from "./formatters";

interface JobCardProps {
  job: JobPublicResponse;
  isSelected: boolean;
  onSelect: (jobId: string) => void;
}

const MAX_VISIBLE_SKILLS = 6;

export function JobCard({ job, isSelected, onSelect }: JobCardProps) {
  const postedLabel = formatPostedDate(job.posted_at);
  const employmentLabel = formatEnumLabel(job.employment_type);
  const experienceLabel = formatEnumLabel(job.experience_level);
  const skills = normalizeSkills(job.required_skills);
  const visibleSkills = skills.slice(0, MAX_VISIBLE_SKILLS);
  const remainingSkillCount = Math.max(0, skills.length - MAX_VISIBLE_SKILLS);

  return (
    <button
      type="button"
      onClick={() => onSelect(job.id)}
      aria-pressed={isSelected}
      className={cn(
        "group w-full rounded-xl border p-4 text-left transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 sm:p-5",
        isSelected
          ? "border-primary/60 bg-primary/[0.06] shadow-sm"
          : "border-border bg-card hover:border-primary/35 hover:bg-card/80"
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="truncate text-base font-semibold text-foreground transition-colors group-hover:text-primary">
              {job.title}
            </h3>
            {job.source_name && (
              <Badge
                variant="outline"
                className="border-border/80 bg-muted/40 text-[11px] font-normal text-muted-foreground"
              >
                {job.source_name}
              </Badge>
            )}
          </div>
          <p className="text-sm font-medium text-muted-foreground">{job.company}</p>
        </div>

        <span
          className={cn(
            "inline-flex size-7 shrink-0 items-center justify-center rounded-lg border transition-colors",
            isSelected
              ? "border-primary/40 bg-primary/15 text-primary"
              : "border-border/60 text-muted-foreground group-hover:border-primary/30 group-hover:text-foreground"
          )}
          aria-hidden="true"
        >
          <ChevronRight className="size-4" />
        </span>
      </div>

      {/* Metadata strip */}
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-muted-foreground">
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
          <span className="inline-flex items-center gap-1.5">
            <Calendar className="size-3.5 text-muted-foreground/80" />
            <span>{postedLabel}</span>
          </span>
        )}
      </div>

      {/* Required skills */}
      {visibleSkills.length > 0 && (
        <ul
          aria-label="Required skills"
          className="mt-3.5 flex flex-wrap items-center gap-2"
        >
          {visibleSkills.map((skill) => (
            <li
              key={skill}
              className="inline-flex items-center rounded-md border border-slate-300/90 bg-slate-100 px-2.5 py-1 text-xs font-medium leading-none text-slate-800 dark:border-blue-400/25 dark:bg-slate-800/90 dark:text-slate-100"
            >
              {skill}
            </li>
          ))}
          {remainingSkillCount > 0 && (
            <li className="text-xs font-medium text-muted-foreground">
              +{remainingSkillCount} more
            </li>
          )}
        </ul>
      )}
    </button>
  );
}
