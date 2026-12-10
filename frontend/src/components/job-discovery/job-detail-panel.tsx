"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  Briefcase,
  Building2,
  Calendar,
  ExternalLink,
  Layers,
  MapPin,
  RefreshCw,
  Sparkles,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { ApiClientError, fetchJobById } from "@/lib/api-client";
import { cn } from "cn";
import type { JobPublicResponse } from "@/types/jobs";
import {
  formatEnumLabel,
  formatPostedDate,
  isSafeHttpUrl,
  normalizeSkills,
  parseDescriptionBlocks,
} from "./formatters";

interface JobDetailPanelProps {
  jobId: string | null;
  onClose: () => void;
}

interface JobDetailBodyProps {
  job: JobPublicResponse | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onClose: () => void;
}

function MetadataItem({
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
    <div className="flex items-start gap-2.5 rounded-lg border border-border/60 bg-background/50 px-3 py-2.5">
      <Icon className={cn("mt-0.5 size-4 shrink-0", iconClassName)} />
      <div className="min-w-0 space-y-0.5">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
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
  onRetry,
  onClose,
}: JobDetailBodyProps) {
  if (loading) {
    return (
      <div className="space-y-4 p-5 sm:p-6" aria-label="Loading job details">
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1 space-y-2">
            <div className="h-6 w-3/4 animate-pulse rounded bg-muted" />
            <div className="h-4 w-1/2 animate-pulse rounded bg-muted" />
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
          <div className="h-14 animate-pulse rounded-lg bg-muted" />
          <div className="h-14 animate-pulse rounded-lg bg-muted" />
        </div>
        <Separator />
        <div className="flex flex-wrap gap-2">
          <div className="h-7 w-20 animate-pulse rounded-md bg-muted" />
          <div className="h-7 w-24 animate-pulse rounded-md bg-muted" />
          <div className="h-7 w-16 animate-pulse rounded-md bg-muted" />
        </div>
        <Separator />
        <div className="space-y-2.5">
          <div className="h-4 w-full animate-pulse rounded bg-muted" />
          <div className="h-4 w-11/12 animate-pulse rounded bg-muted" />
          <div className="h-4 w-4/5 animate-pulse rounded bg-muted" />
          <div className="h-4 w-full animate-pulse rounded bg-muted" />
          <div className="h-4 w-3/4 animate-pulse rounded bg-muted" />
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

  const metadataEntries = Object.entries(job.job_metadata ?? {}).filter(
    ([, value]) =>
      value !== null &&
      value !== undefined &&
      String(value).trim().length > 0
  );

  const hasMetadata =
    Boolean(job.location) ||
    Boolean(employmentLabel) ||
    Boolean(experienceLabel) ||
    Boolean(postedLabel) ||
    metadataEntries.length > 0;

  return (
    <div className="space-y-6 p-5 sm:p-6">
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-2">
          {job.source_name && (
            <Badge
              variant="outline"
              className="border-primary/35 bg-primary/10 px-2.5 py-0.5 text-[11px] font-medium text-primary"
            >
              Source: {job.source_name}
            </Badge>
          )}
          <h2 className="break-words text-xl font-semibold tracking-tight leading-snug text-foreground">
            {job.title}
          </h2>
          <p className="inline-flex items-center gap-2 text-sm font-medium text-muted-foreground">
            <Building2 className="size-4 shrink-0 text-[var(--brand-cyan)]" />
            <span className="break-words">{job.company}</span>
          </p>
        </div>

        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          onClick={onClose}
          aria-label="Close job details"
          className="shrink-0"
        >
          <X className="size-4" />
        </Button>
      </div>

      {/* Metadata grid */}
      {hasMetadata && (
        <div className="grid gap-2.5 sm:grid-cols-2">
          {job.location && (
            <MetadataItem
              icon={MapPin}
              iconClassName="text-[var(--brand-cyan)]"
              label="Location"
              value={job.location}
            />
          )}
          {employmentLabel && (
            <MetadataItem
              icon={Briefcase}
              iconClassName="text-primary"
              label="Employment"
              value={employmentLabel}
            />
          )}
          {experienceLabel && (
            <MetadataItem
              icon={Sparkles}
              iconClassName="text-[var(--brand-violet)]"
              label="Experience"
              value={experienceLabel}
            />
          )}
          {postedLabel && (
            <MetadataItem
              icon={Calendar}
              iconClassName="text-muted-foreground"
              label="Posted"
              value={postedLabel}
            />
          )}
          {metadataEntries.map(([key, value]) => (
            <MetadataItem
              key={key}
              icon={Layers}
              iconClassName="text-muted-foreground"
              label={formatEnumLabel(key) ?? key}
              value={String(value)}
            />
          ))}
        </div>
      )}

      {/* External URL */}
      {isSafeHttpUrl(job.source_url) && (
        <div>
          <a
            href={job.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className={cn(
              buttonVariants({ variant: "default", size: "lg" }),
              "w-full gap-2 sm:w-auto"
            )}
          >
            View Original Posting
            <ExternalLink className="size-3.5" />
          </a>
        </div>
      )}

      <Separator />

      {/* Required skills */}
      <div className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Required Skills{skills.length > 0 ? ` (${skills.length})` : ""}
          </h3>
        </div>
        {skills.length > 0 ? (
          <ul
            aria-label="Required skills"
            className="flex flex-wrap gap-2"
          >
            {skills.map((skill) => (
              <li
                key={skill}
                className="inline-flex items-center rounded-md border border-slate-300/90 bg-slate-100 px-2.5 py-1 text-xs font-medium leading-snug text-slate-800 dark:border-cyan-400/25 dark:bg-slate-800/90 dark:text-slate-100"
              >
                {skill}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-xs text-muted-foreground">
            No structured skills listed by source.
          </p>
        )}
      </div>

      <Separator />

      {/* Structured Role Description */}
      <div className="space-y-3">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          Role Description
        </h3>
        {descriptionBlocks.length > 0 ? (
          <div className="space-y-4 overflow-x-hidden">
            {descriptionBlocks.map((block, index) => {
              if (block.type === "heading") {
                return (
                  <h4
                    key={index}
                    className="pt-2 text-sm font-semibold tracking-tight text-foreground first:pt-0"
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

export function JobDetailPanel({ jobId, onClose }: JobDetailPanelProps) {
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
    return () => window.removeEventListener("keydown", onKeyDown);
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
      <div className="hidden rounded-xl border border-dashed border-border bg-card/40 p-8 text-center xl:flex xl:flex-col xl:items-center xl:justify-center">
        <Briefcase className="mb-3 size-8 text-muted-foreground/60" />
        <p className="text-sm font-medium text-foreground">
          Select a job to inspect details
        </p>
        <p className="mt-1 max-w-xs text-xs leading-relaxed text-muted-foreground">
          Full role descriptions, metadata, and original posting links are fetched live from PostgreSQL.
        </p>
      </div>
    );
  }

  const loading = fetchState.resolvedKey !== currentRequestKey;
  const job = loading ? null : fetchState.job;
  const error = loading ? null : fetchState.error;
  const handleRetry = () => setRetryNonce((c) => c + 1);

  return (
    <>
      {/* Desktop sticky split panel */}
      <aside
        aria-label="Selected job details"
        className="hidden rounded-xl border border-border bg-card xl:sticky xl:top-24 xl:block xl:max-h-[calc(100vh-7rem)] xl:overflow-y-auto"
      >
        <JobDetailBody
          job={job}
          loading={loading}
          error={error}
          onRetry={handleRetry}
          onClose={onClose}
        />
      </aside>

      {/* Tablet/Mobile slide-over drawer */}
      <div
        className="fixed inset-0 z-50 flex justify-end xl:hidden"
        role="dialog"
        aria-modal="true"
        aria-label="Job details"
      >
        <div
          className="fixed inset-0 bg-black/65 backdrop-blur-xs"
          onClick={onClose}
        />
        <aside className="relative z-10 h-full w-full max-w-xl overflow-y-auto border-l border-border bg-card shadow-2xl">
          <JobDetailBody
            job={job}
            loading={loading}
            error={error}
            onRetry={handleRetry}
            onClose={onClose}
          />
        </aside>
      </div>
    </>
  );
}
