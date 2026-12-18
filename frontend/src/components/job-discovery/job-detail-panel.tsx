"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import {
  AlertCircle,
  ArrowLeft,
  Briefcase,
  Building2,
  Calendar,
  Check,
  ExternalLink,
  Layers,
  MapPin,
  RefreshCw,
  Sparkles,
  X,
} from "lucide-react";

import { OpticalAperture } from "@/components/motion";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { ApiClientError, fetchJobById } from "@/lib/api-client";
import { cn } from "cn";
import type { JobPublicResponse } from "@/types/jobs";
import {
  formatEnumLabel,
  formatMetadataSignal,
  formatPostedDate,
  getSourceAttributionText,
  isSafeHttpUrl,
  normalizeSkills,
  parseDescriptionBlocks,
} from "./formatters";
import { getCompanyInitials } from "./job-card";

interface JobDetailPanelProps {
  jobId: string | null;
  totalCatalogCount?: number;
  activeSkills?: string[];
  onToggleSkillFilter?: (skill: string) => void;
  onClose: () => void;
}

interface JobDetailBodyProps {
  job: JobPublicResponse | null;
  loading: boolean;
  error: string | null;
  activeSkills: string[];
  onToggleSkillFilter?: (skill: string) => void;
  onRetry: () => void;
  onClose: () => void;
}

function SignalCell({
  icon: Icon,
  iconClassName,
  label,
  value,
}: {
  icon: React.ComponentType<{ className?: string }>;
  iconClassName?: string;
  label: string;
  value: string;
}) {
  return (
    <div className="flex items-start gap-2.5 rounded-xl border border-border bg-surface-2/75 px-3.5 py-2.5">
      <Icon className={cn("mt-0.5 size-4 shrink-0", iconClassName)} />
      <div className="min-w-0 space-y-0.5">
        <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
          {label}
        </p>
        <p className="break-words text-sm font-medium leading-snug text-foreground">
          {value}
        </p>
      </div>
    </div>
  );
}

function JobDetailBody({
  job,
  loading,
  error,
  activeSkills,
  onToggleSkillFilter,
  onRetry,
  onClose,
}: JobDetailBodyProps) {
  if (loading) {
    return (
      <div className="space-y-5 p-5 sm:p-6" aria-label="Loading job details" aria-busy="true">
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
            aria-label="Close job details"
          >
            <X className="size-4" />
          </Button>
        </div>

        <div className="grid gap-2.5 sm:grid-cols-2">
          <div className="optical-shimmer h-14 rounded-xl bg-surface-2" />
          <div className="optical-shimmer h-14 rounded-xl bg-surface-2" />
          <div className="optical-shimmer h-14 rounded-xl bg-surface-2" />
          <div className="optical-shimmer h-14 rounded-xl bg-surface-2" />
        </div>

        <div className="flex flex-wrap gap-2 border-y border-border/75 py-4">
          <div className="optical-shimmer h-7 w-20 rounded-md bg-surface-2" />
          <div className="optical-shimmer h-7 w-24 rounded-md bg-surface-2" />
          <div className="optical-shimmer h-7 w-16 rounded-md bg-surface-2" />
        </div>

        <div className="space-y-2.5">
          <div className="optical-shimmer h-4 w-full rounded bg-surface-2" />
          <div className="optical-shimmer h-4 w-11/12 rounded bg-surface-2" />
          <div className="optical-shimmer h-4 w-4/5 rounded bg-surface-2" />
          <div className="optical-shimmer h-4 w-3/4 rounded bg-surface-2" />
        </div>
      </div>
    );
  }

  if (error || !job) {
    return (
      <div className="space-y-4 p-5 sm:p-6">
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-2 text-sm font-medium text-destructive">
            <AlertCircle className="size-4" />
            Failed to load job details
          </span>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={onClose}
            aria-label="Close job details"
          >
            <X className="size-4" />
          </Button>
        </div>
        <p className="text-sm leading-relaxed text-muted-foreground">
          {error ?? "Job details could not be retrieved."}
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
            Close
          </Button>
        </div>
      </div>
    );
  }

  const postedLabel = formatPostedDate(job.posted_at);
  const employmentLabel = formatEnumLabel(job.employment_type);
  const experienceLabel = formatEnumLabel(job.experience_level);
  const skills = normalizeSkills(job.required_skills);
  const descriptionBlocks = parseDescriptionBlocks(job.description);
  const activeSkillsSet = new Set(activeSkills.map((s) => s.toLowerCase()));
  const initials = getCompanyInitials(job.company);

  const metadataEntries = Object.entries(job.job_metadata ?? {})
    .map(([key, value]) => {
      const formatted = formatMetadataSignal(key, value);
      return formatted ? { key, ...formatted } : null;
    })
    .filter((entry): entry is { key: string; label: string; value: string } => entry !== null);

  const attributionText = getSourceAttributionText(job.source_name, job.job_metadata);

  const hasMetadata =
    Boolean(job.location) ||
    Boolean(employmentLabel) ||
    Boolean(experienceLabel) ||
    Boolean(postedLabel) ||
    metadataEntries.length > 0;

  return (
    <div key={job.id} className="optical-page-enter space-y-6 p-5 sm:p-6">
      {/* Dossier Header */}
      <div className="space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-start gap-3">
            <div
              aria-hidden="true"
              className="mt-0.5 flex size-11 shrink-0 items-center justify-center rounded-xl border border-primary/35 bg-primary/10 font-heading text-sm font-semibold text-primary"
            >
              {initials}
            </div>
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-primary">
                  Role Dossier
                </span>
                {job.source_name && (
                  <Badge
                    variant="outline"
                    className="border-border-strong bg-surface-2 px-2 py-0 font-mono text-[10px] uppercase tracking-wider text-muted-foreground"
                  >
                    {job.source_name}
                  </Badge>
                )}
              </div>
              <h2 className="break-words font-heading text-lg font-semibold leading-snug tracking-tight text-foreground sm:text-xl">
                {job.title}
              </h2>
              <p className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground">
                <Building2 className="size-3.5 shrink-0 text-[var(--brand-cyan)]" />
                <span className="break-words">{job.company}</span>
              </p>
            </div>
          </div>

          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={onClose}
            aria-label="Close job details"
            className="hidden shrink-0 lg:inline-flex"
          >
            <X className="size-4" />
          </Button>
        </div>

        {(isSafeHttpUrl(job.source_url) || attributionText) && (
          <div className="space-y-2">
            {isSafeHttpUrl(job.source_url) && (
              <div>
                <a
                  href={job.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={cn(
                    buttonVariants({ variant: "default", size: "default" }),
                    "h-9 w-full gap-2 font-medium sm:w-auto sm:px-4"
                  )}
                >
                  View Original Posting
                  <ExternalLink className="size-3.5" />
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

      {/* Signal Matrix */}
      {hasMetadata && (
        <div className="grid gap-2.5 sm:grid-cols-2">
          {job.location && (
            <SignalCell
              icon={MapPin}
              iconClassName="text-[var(--brand-cyan)]"
              label="Location"
              value={job.location}
            />
          )}
          {employmentLabel && (
            <SignalCell
              icon={Briefcase}
              iconClassName="text-primary"
              label="Employment"
              value={employmentLabel}
            />
          )}
          {experienceLabel && (
            <SignalCell
              icon={Sparkles}
              iconClassName="text-[var(--brand-violet)]"
              label="Experience"
              value={experienceLabel}
            />
          )}
          {postedLabel && (
            <SignalCell
              icon={Calendar}
              iconClassName="text-muted-foreground"
              label="Posted"
              value={postedLabel}
            />
          )}
          {metadataEntries.map((entry) => (
            <SignalCell
              key={entry.key}
              icon={Layers}
              iconClassName="text-muted-foreground"
              label={entry.label}
              value={entry.value}
            />
          ))}
        </div>
      )}

      {/* Interactive Required Skills Band */}
      <div className="space-y-3 border-y border-border/80 py-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
            Required Skills{skills.length > 0 ? ` (${skills.length})` : ""}
          </h3>
          {onToggleSkillFilter && skills.length > 0 && (
            <span className="text-[11px] text-muted-foreground">
              Click skill to filter catalog
            </span>
          )}
        </div>

        {skills.length > 0 ? (
          <ul aria-label="Required skills" className="flex flex-wrap gap-2">
            {skills.map((skill) => {
              const isFiltered = activeSkillsSet.has(skill.toLowerCase());
              if (!onToggleSkillFilter) {
                return (
                  <li
                    key={skill}
                    className="inline-flex items-center rounded-md border border-primary/25 bg-primary/[0.08] px-2.5 py-1 text-xs font-medium text-foreground"
                  >
                    {skill}
                  </li>
                );
              }
              return (
                <li key={skill}>
                  <button
                    type="button"
                    aria-pressed={isFiltered}
                    onClick={() => onToggleSkillFilter(skill)}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50",
                      isFiltered
                        ? "border-primary/55 bg-primary/15 text-primary"
                        : "border-border-strong/80 bg-surface-2 text-foreground/90 hover:border-primary/40 hover:bg-primary/[0.08]"
                    )}
                  >
                    {isFiltered && <Check className="size-3 shrink-0" />}
                    <span>{skill}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="text-xs text-muted-foreground">
            No structured skills listed by source.
          </p>
        )}
      </div>

      {/* Editorial Role Specification */}
      <div className="space-y-3.5">
        <h3 className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
          Role Specification
        </h3>
        {descriptionBlocks.length > 0 ? (
          <div className="space-y-4 overflow-x-hidden">
            {descriptionBlocks.map((block, index) => {
              if (block.type === "heading") {
                return (
                  <h4
                    key={index}
                    className="pt-2 font-heading text-sm font-semibold tracking-tight text-foreground first:pt-0"
                  >
                    {block.text}
                  </h4>
                );
              }
              if (block.type === "list") {
                return (
                  <ul
                    key={index}
                    className="list-disc space-y-2 pl-5 text-sm leading-6 text-muted-foreground marker:text-primary/80"
                  >
                    {block.items.map((item, itemIdx) => (
                      <li key={itemIdx} className="break-words">
                        {item}
                      </li>
                    ))}
                  </ul>
                );
              }
              return (
                <p
                  key={index}
                  className="break-words text-sm leading-7 text-muted-foreground"
                >
                  {block.text}
                </p>
              );
            })}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            No job description provided by source.
          </p>
        )}
      </div>
    </div>
  );
}

export function JobDetailPanel({
  jobId,
  totalCatalogCount,
  activeSkills = [],
  onToggleSkillFilter,
  onClose,
}: JobDetailPanelProps) {
  const [retryNonce, setRetryNonce] = useState(0);
  const [fetchState, setFetchState] = useState<{
    resolvedKey: string | null;
    job: JobPublicResponse | null;
    error: string | null;
  }>({
    resolvedKey: null,
    job: null,
    error: null,
  });

  const currentRequestKey = jobId ? `${jobId}|${retryNonce}` : null;

  useEffect(() => {
    if (!jobId) return;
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
  }, [jobId, onClose]);

  useEffect(() => {
    if (!jobId || !currentRequestKey) return;

    const controller = new AbortController();
    let active = true;
    const keyForCall = currentRequestKey;

    fetchJobById(jobId, { signal: controller.signal })
      .then((data) => {
        if (!active) return;
        setFetchState({
          resolvedKey: keyForCall,
          job: data,
          error: null,
        });
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        setFetchState({
          resolvedKey: keyForCall,
          job: null,
          error:
            err instanceof ApiClientError
              ? err.message
              : "Unable to load job details.",
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [jobId, currentRequestKey]);

  if (!jobId) {
    return (
      <div className="surface-optical hidden min-h-[380px] flex-col items-center justify-center rounded-2xl border border-dashed border-border-strong/80 bg-card/60 p-8 text-center lg:flex">
        <OpticalAperture size="lg" variant="ambient" className="mb-4" />
        <p className="font-heading text-base font-semibold text-foreground">
          Opportunity Dossier Ready
        </p>
        <p className="mt-1.5 max-w-xs text-xs leading-relaxed text-muted-foreground">
          {totalCatalogCount && totalCatalogCount > 0
            ? `Select any of the ${totalCatalogCount} live PostgreSQL opportunities to inspect required skills, role specifications, and source links.`
            : "Select a job listing to inspect required skills, role specifications, and source links fetched from PostgreSQL."}
        </p>
      </div>
    );
  }

  const loading = fetchState.resolvedKey !== currentRequestKey;
  const job = loading ? null : fetchState.job;
  const error = loading ? null : fetchState.error;
  const handleRetry = () => setRetryNonce((c) => c + 1);

  const mobileSheet = (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center sm:items-center sm:justify-end lg:hidden"
      role="dialog"
      aria-modal="true"
      aria-label="Job details"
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
            Back to listings
          </button>
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            onClick={onClose}
            aria-label="Close job details sheet"
          >
            <X className="size-4" />
          </Button>
        </div>
        <div className="flex-1 overflow-y-auto">
          <JobDetailBody
            job={job}
            loading={loading}
            error={error}
            activeSkills={activeSkills}
            onToggleSkillFilter={onToggleSkillFilter}
            onRetry={handleRetry}
            onClose={onClose}
          />
        </div>
      </aside>
    </div>
  );

  return (
    <>
      {/* Desktop sticky inspector */}
      <aside
        aria-label="Selected job details"
        className="surface-optical hidden rounded-2xl border border-border-strong/75 bg-card lg:sticky lg:top-20 lg:block lg:max-h-[calc(100vh-6.5rem)] lg:overflow-y-auto"
      >
        <JobDetailBody
          job={job}
          loading={loading}
          error={error}
          activeSkills={activeSkills}
          onToggleSkillFilter={onToggleSkillFilter}
          onRetry={handleRetry}
          onClose={onClose}
        />
      </aside>

      {/* Mobile / Tablet Deliberate Slide-Up Sheet */}
      {typeof document !== "undefined"
        ? createPortal(mobileSheet, document.body)
        : mobileSheet}
    </>
  );
}
