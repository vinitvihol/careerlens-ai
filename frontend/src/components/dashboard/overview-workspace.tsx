"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Briefcase,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Compass,
  Database,
  FileText,
  GitCompareArrows,
  Layers,
  Lock,
  MapPin,
  RefreshCw,
  Server,
  Upload,
} from "lucide-react";

import { getCompanyInitials } from "@/components/job-discovery/job-card";
import {
  formatEnumLabel,
  formatPostedDate,
  normalizeSkills,
} from "@/components/job-discovery/formatters";
import {
  AnimatedNumber,
  OpticalAperture,
  StaggerItem,
} from "@/components/motion";
import {
  formatFileSize,
  formatUploadDate,
} from "@/components/resume-analyzer/formatters";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/hooks/use-auth";
import { useBackendHealth } from "@/hooks/use-backend-health";
import { ApiClientError, fetchJobs, fetchResumes } from "@/lib/api-client";
import { cn } from "cn";
import type { JobPublicResponse } from "@/types/jobs";
import type { ResumeSummaryResponse } from "@/types/resumes";

interface JobsSnapshotState {
  resolvedNonce: number | null;
  items: JobPublicResponse[];
  total: number;
  error: string | null;
}

interface ResumesSnapshotState {
  resolvedKey: string | null;
  items: ResumeSummaryResponse[];
  total: number;
  error: string | null;
}

const ROADMAP_MODULES = [
  {
    title: "Skill Gap Analysis",
    href: "/dashboard/skill-gap-analysis",
    icon: Compass,
    summary:
      "Prioritize missing competencies by comparing target roles against extracted resume evidence.",
  },
  {
    title: "Applications",
    href: "/dashboard/applications",
    icon: ClipboardCheck,
    summary:
      "Track saved and submitted opportunities linked to the migrated PostgreSQL schema.",
  },
  {
    title: "Analytics",
    href: "/dashboard/analytics",
    icon: BarChart3,
    summary:
      "Pipeline metrics and skill demand trends derived strictly from real user records.",
  },
] as const;

export function OverviewWorkspace() {
  const {
    token,
    user,
    status: authStatus,
    sessionMessage,
    handleUnauthorized,
  } = useAuth();
  const {
    status: healthStatus,
    data: healthData,
    error: healthError,
    refresh: refreshHealth,
  } = useBackendHealth();

  const [jobsNonce, setJobsNonce] = useState(0);
  const [jobsState, setJobsState] = useState<JobsSnapshotState>({
    resolvedNonce: null,
    items: [],
    total: 0,
    error: null,
  });

  const [resumesNonce, setResumesNonce] = useState(0);
  const [resumesState, setResumesState] = useState<ResumesSnapshotState>({
    resolvedKey: null,
    items: [],
    total: 0,
    error: null,
  });

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    fetchJobs(
      {
        limit: 3,
        offset: 0,
        sort_by: "posted_at",
        sort_order: "desc",
      },
      { signal: controller.signal }
    )
      .then((res) => {
        if (!active) return;
        setJobsState({
          resolvedNonce: jobsNonce,
          items: res.items,
          total: res.total,
          error: null,
        });
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        setJobsState({
          resolvedNonce: jobsNonce,
          items: [],
          total: 0,
          error:
            err instanceof ApiClientError
              ? err.message
              : "Could not load job catalog from FastAPI.",
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [jobsNonce]);

  const resumesRequestKey =
    authStatus === "authenticated" && token ? `${token}:${resumesNonce}` : null;

  useEffect(() => {
    if (!resumesRequestKey || !token) return;

    const controller = new AbortController();
    let active = true;

    fetchResumes(token, { signal: controller.signal })
      .then((res) => {
        if (!active) return;
        setResumesState({
          resolvedKey: resumesRequestKey,
          items: res.items,
          total: res.total,
          error: null,
        });
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        if (err instanceof ApiClientError && err.statusCode === 401) {
          handleUnauthorized();
          return;
        }
        setResumesState({
          resolvedKey: resumesRequestKey,
          items: [],
          total: 0,
          error:
            err instanceof ApiClientError
              ? err.message
              : "Could not load resume history.",
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [resumesRequestKey, token, handleUnauthorized]);

  const jobsLoading = jobsState.resolvedNonce !== jobsNonce;
  const jobsData = jobsState.resolvedNonce === jobsNonce ? jobsState : null;

  const resumesLoading =
    resumesRequestKey !== null && resumesState.resolvedKey !== resumesRequestKey;
  const resumesData =
    resumesRequestKey !== null && resumesState.resolvedKey === resumesRequestKey
      ? resumesState
      : null;

  function handleRefreshAll() {
    setJobsNonce((n) => n + 1);
    if (authStatus === "authenticated") {
      setResumesNonce((n) => n + 1);
    }
    void refreshHealth();
  }

  const displayName = user?.full_name?.trim() || user?.email;
  const isDbHealthy =
    healthStatus === "connected" && healthData?.database === "connected";
  const isDbDegraded =
    healthStatus === "connected" &&
    healthData !== null &&
    healthData.database !== "connected";

  return (
    <div className="mx-auto max-w-7xl space-y-7">
      {/* Editorial Command Header */}
      <header className="flex flex-col gap-5 border-b border-border/80 pb-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <OpticalAperture size="sm" variant="ambient" className="size-5" />
            <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-primary">
              Optical Command Center
            </span>
            <Badge
              variant="outline"
              className="border-border-strong bg-surface-2 font-mono text-[10px] uppercase tracking-wider text-muted-foreground"
            >
              PostgreSQL · Live Workspace
            </Badge>
          </div>

          <h1 className="font-heading text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            {authStatus === "authenticated" && displayName
              ? `Welcome back, ${displayName}`
              : "Career Intelligence Workspace"}
          </h1>

          <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
            Live workspace backed directly by FastAPI and PostgreSQL. Explore indexed job
            postings, inspect your private PyMuPDF resume archive, and monitor backend
            connectivity.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            href="/dashboard/resume-analyzer"
            className={cn(
              buttonVariants({ variant: "default", size: "sm" }),
              "optical-interactive gap-1.5 px-3.5"
            )}
          >
            <Upload className="size-3.5" />
            Analyze Resume
          </Link>
          <Link
            href="/dashboard/job-discovery"
            className={cn(
              buttonVariants({ variant: "outline", size: "sm" }),
              "optical-interactive gap-1.5 border-border-strong bg-surface-2 px-3.5 hover:bg-surface-3"
            )}
          >
            <Briefcase className="size-3.5" />
            Explore Jobs
          </Link>
          <Link
            href="/dashboard/job-matching"
            className={cn(
              buttonVariants({ variant: "outline", size: "sm" }),
              "optical-interactive gap-1.5 border-primary/35 bg-primary/10 px-3.5 text-primary hover:bg-primary/15"
            )}
          >
            <GitCompareArrows className="size-3.5" />
            Match Resume
          </Link>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={handleRefreshAll}
            disabled={jobsLoading || healthStatus === "loading"}
            className="gap-1.5 text-muted-foreground hover:text-foreground"
          >
            <RefreshCw
              className={cn(
                "size-3.5",
                (jobsLoading || healthStatus === "loading") && "animate-spin"
              )}
            />
            Refresh
          </Button>
        </div>
      </header>

      {/* Unified Asymmetric Telemetry Strip (Replaces 3 Equal Cards) */}
      <section
        aria-label="Live workspace telemetry strip"
        className="surface-optical overflow-hidden rounded-2xl border border-border-strong/80 bg-card"
      >
        <div className="grid divide-y divide-border/80 lg:grid-cols-12 lg:divide-x lg:divide-y-0">
          {/* Primary Focal Zone (5 cols): Live Job Catalog */}
          <div className="flex min-w-0 flex-col justify-between gap-4 p-5 sm:p-6 lg:col-span-5">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                01 · Indexed Job Catalog
              </span>
              <Badge
                variant="outline"
                className="border-primary/35 bg-primary/10 font-mono text-[10px] text-primary"
              >
                GET /api/jobs
              </Badge>
            </div>

            {jobsLoading ? (
              <div className="space-y-2 py-1" aria-busy="true">
                <div className="optical-shimmer h-9 w-24 rounded-lg bg-surface-2" />
                <div className="optical-shimmer h-3.5 w-48 rounded bg-surface-2" />
              </div>
            ) : jobsData?.error ? (
              <div className="space-y-1.5">
                <p className="font-heading text-2xl font-semibold text-destructive">
                  Unavailable
                </p>
                <p className="line-clamp-2 text-xs text-muted-foreground">
                  {jobsData.error}
                </p>
              </div>
            ) : (
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-heading text-4xl font-semibold tracking-tight text-foreground">
                    <AnimatedNumber value={jobsData?.total ?? 0} />
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Live opportunities persisted in PostgreSQL
                  </p>
                </div>
                <Link
                  href="/dashboard/job-discovery"
                  className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-primary hover:underline"
                >
                  Open catalog
                  <ArrowRight className="size-3.5" />
                </Link>
              </div>
            )}
          </div>

          {/* Secondary Zone (4 cols): User-Scoped Resume Archive */}
          <div className="flex min-w-0 flex-col justify-between gap-4 bg-surface-2/35 p-5 sm:p-6 lg:col-span-4">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                02 · Your Resume Archive
              </span>
              <FileText className="size-4 text-primary" />
            </div>

            {authStatus === "checking" || resumesLoading ? (
              <div className="space-y-2 py-1" aria-busy="true">
                <div className="optical-shimmer h-8 w-20 rounded-lg bg-surface-3" />
                <div className="optical-shimmer h-3.5 w-40 rounded bg-surface-3" />
              </div>
            ) : authStatus === "unauthenticated" ? (
              <div className="space-y-2">
                <div className="flex items-center gap-2">
                  <Lock className="size-4 text-muted-foreground" />
                  <span className="font-heading text-xl font-semibold text-foreground">
                    Signed Out
                  </span>
                </div>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  <Link
                    href="/dashboard/resume-analyzer"
                    className="font-medium text-primary hover:underline"
                  >
                    Sign in
                  </Link>{" "}
                  to access your private PyMuPDF uploads.
                </p>
              </div>
            ) : resumesData?.error ? (
              <div className="space-y-1">
                <p className="font-heading text-xl font-semibold text-destructive">
                  Error loading archive
                </p>
                <p className="line-clamp-2 text-xs text-muted-foreground">
                  {resumesData.error}
                </p>
              </div>
            ) : (
              <div className="flex items-end justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <p className="font-heading text-3xl font-semibold tracking-tight text-foreground">
                    <AnimatedNumber value={resumesData?.total ?? 0} />
                  </p>
                  <p className="mt-1 truncate text-xs text-muted-foreground">
                    Scoped to{" "}
                    <span className="font-medium text-foreground">
                      {user?.email ?? "account"}
                    </span>
                  </p>
                </div>
                <Link
                  href="/dashboard/resume-analyzer"
                  className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-primary hover:underline"
                >
                  Open
                  <ArrowRight className="size-3.5" />
                </Link>
              </div>
            )}
          </div>

          {/* Tertiary Zone (3 cols): FastAPI & PostgreSQL Health */}
          <div className="flex min-w-0 flex-col justify-between gap-4 p-5 sm:p-6 lg:col-span-3">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                03 · System Health
              </span>
              <Server className="size-4 text-muted-foreground" />
            </div>

            {healthStatus === "loading" ? (
              <div className="space-y-2 py-1" aria-busy="true">
                <div className="optical-shimmer h-7 w-28 rounded bg-surface-2" />
                <div className="optical-shimmer h-3.5 w-32 rounded bg-surface-2" />
              </div>
            ) : isDbHealthy && healthData ? (
              <div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="size-4 shrink-0 text-emerald-500" />
                  <p className="font-heading text-xl font-semibold text-foreground">
                    Connected
                  </p>
                </div>
                <p className="mt-1.5 font-mono text-[11px] text-muted-foreground">
                  DB: <span className="text-foreground">{healthData.database}</span> ·
                  v{healthData.version}
                </p>
              </div>
            ) : isDbDegraded && healthData ? (
              <div>
                <div className="flex items-center gap-2 text-amber-600 dark:text-amber-300">
                  <AlertTriangle className="size-4 shrink-0" />
                  <p className="font-heading text-xl font-semibold">DB Degraded</p>
                </div>
                <p className="mt-1.5 font-mono text-[11px] text-muted-foreground">
                  DB: <span className="text-foreground">{healthData.database}</span> ·
                  API up
                </p>
              </div>
            ) : (
              <div>
                <div className="flex items-center gap-2 text-destructive">
                  <AlertCircle className="size-4 shrink-0" />
                  <p className="font-heading text-xl font-semibold">Offline</p>
                </div>
                <p className="mt-1.5 line-clamp-2 text-xs text-muted-foreground">
                  {healthError ?? "Could not reach /api/health."}
                </p>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Asymmetric 7/5 Live Workspace Split */}
      <section className="grid items-start gap-6 xl:grid-cols-12">
        {/* Left (7 cols): Recent Job Opportunities Ledger */}
        <div className="surface-optical overflow-hidden rounded-2xl border border-border-strong/75 bg-card xl:col-span-7">
          <div className="flex items-start justify-between gap-4 border-b border-border/80 bg-surface-2/40 px-5 py-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <h2 className="font-heading text-base font-semibold tracking-tight text-foreground">
                  Recent Job Opportunities
                </h2>
                <Badge
                  variant="outline"
                  className="border-primary/35 bg-primary/10 font-mono text-[10px] uppercase tracking-wider text-primary"
                >
                  Live
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                Latest roles indexed from PostgreSQL ordered by posting date.
              </p>
            </div>
            <Link
              href="/dashboard/job-discovery"
              className={cn(
                buttonVariants({ variant: "ghost", size: "sm" }),
                "shrink-0 gap-1 text-primary hover:text-primary"
              )}
            >
              View all
              <ArrowRight className="size-3.5" />
            </Link>
          </div>

          <div className="p-4 sm:p-5">
            {jobsLoading ? (
              <div className="space-y-3" aria-busy="true">
                {[0, 1, 2].map((idx) => (
                  <div
                    key={idx}
                    className="optical-shimmer h-20 rounded-xl border border-border bg-surface-2/60"
                  />
                ))}
              </div>
            ) : jobsData?.error ? (
              <div className="flex flex-col items-start justify-between gap-3 rounded-xl border border-destructive/35 bg-destructive/10 p-4 sm:flex-row sm:items-center">
                <div className="flex items-start gap-2.5 text-sm text-destructive">
                  <AlertCircle className="mt-0.5 size-4 shrink-0" />
                  <div>
                    <p className="font-medium">Unable to load live job listings</p>
                    <p className="mt-0.5 text-xs opacity-90">{jobsData.error}</p>
                  </div>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setJobsNonce((n) => n + 1)}
                  className="shrink-0 border-destructive/40 bg-background/70"
                >
                  Retry
                </Button>
              </div>
            ) : jobsData && jobsData.items.length === 0 ? (
              <div className="flex flex-col items-center rounded-xl border border-dashed border-border-strong bg-surface-2/60 p-8 text-center">
                <OpticalAperture size="sm" variant="idle" className="mb-3" />
                <p className="font-heading text-sm font-semibold text-foreground">
                  No job listings indexed yet
                </p>
                <p className="mt-1 max-w-sm text-xs text-muted-foreground">
                  Run a job ingestion script to populate PostgreSQL jobs.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-border/75 overflow-hidden rounded-xl border border-border bg-surface-2/35">
                {jobsData?.items.map((job, idx) => {
                  const skills = normalizeSkills(job.required_skills);
                  const visibleSkills = skills.slice(0, 3);
                  const overflowCount = skills.length - visibleSkills.length;
                  const initials = getCompanyInitials(job.company);

                  return (
                    <StaggerItem
                      key={job.id}
                      index={idx}
                      stepMs={40}
                      maxDelayMs={160}
                      distance="sm"
                    >
                      <Link
                        href="/dashboard/job-discovery"
                        className="group flex items-start gap-3.5 p-4 transition-colors hover:bg-surface-2/90"
                      >
                        <span
                          aria-hidden="true"
                          className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-lg border border-border-strong bg-card font-heading text-xs font-semibold text-primary"
                        >
                          {initials}
                        </span>

                        <div className="min-w-0 flex-1 space-y-1.5">
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <h3 className="truncate font-heading text-sm font-semibold text-foreground transition-colors group-hover:text-primary">
                              {job.title}
                            </h3>
                            {job.employment_type && (
                              <Badge
                                variant="outline"
                                className="shrink-0 border-border-strong bg-card font-mono text-[10px] uppercase tracking-wider text-muted-foreground"
                              >
                                {formatEnumLabel(job.employment_type)}
                              </Badge>
                            )}
                          </div>

                          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
                            <span className="font-medium text-foreground/85">
                              {job.company}
                            </span>
                            {job.source_name && (
                              <Badge
                                variant="outline"
                                className="border-border-strong/75 bg-card px-1.5 py-0 font-mono text-[10px] font-normal uppercase tracking-wider text-muted-foreground"
                              >
                                {job.source_name}
                              </Badge>
                            )}
                            {job.location && (
                              <span className="inline-flex items-center gap-1">
                                <MapPin className="size-3 text-[var(--brand-cyan)]" />
                                {job.location}
                              </span>
                            )}
                            {job.posted_at && (
                              <span className="inline-flex items-center gap-1 font-mono text-[11px] tabular-nums">
                                <Clock className="size-3" />
                                {formatPostedDate(job.posted_at)}
                              </span>
                            )}
                          </div>

                          {visibleSkills.length > 0 && (
                            <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                              {visibleSkills.map((skill) => (
                                <span
                                  key={skill}
                                  className="rounded border border-border-strong/70 bg-card px-2 py-0.5 text-[11px] text-foreground/90"
                                >
                                  {skill}
                                </span>
                              ))}
                              {overflowCount > 0 && (
                                <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
                                  +{overflowCount} more
                                </span>
                              )}
                            </div>
                          )}
                        </div>
                      </Link>
                    </StaggerItem>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Right (5 cols): Authenticated Resume Pipeline */}
        <div className="surface-optical overflow-hidden rounded-2xl border border-border-strong/75 bg-card xl:col-span-5">
          <div className="flex items-start justify-between gap-4 border-b border-border/80 bg-surface-2/40 px-5 py-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <h2 className="font-heading text-base font-semibold tracking-tight text-foreground">
                  Resume Pipeline
                </h2>
                <Badge
                  variant="outline"
                  className="border-border-strong bg-card font-mono text-[10px] uppercase tracking-wider text-muted-foreground"
                >
                  {authStatus === "authenticated" ? "Authenticated" : "Private"}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                User-isolated PDF uploads &amp; PyMuPDF extraction archive.
              </p>
            </div>
            <Link
              href="/dashboard/resume-analyzer"
              className={cn(
                buttonVariants({ variant: "ghost", size: "sm" }),
                "shrink-0 gap-1 text-primary hover:text-primary"
              )}
            >
              Open
              <ArrowRight className="size-3.5" />
            </Link>
          </div>

          <div className="p-4 sm:p-5">
            {authStatus === "checking" || resumesLoading ? (
              <div className="space-y-2.5" aria-busy="true">
                <div className="optical-shimmer h-16 rounded-xl bg-surface-2" />
                <div className="optical-shimmer h-16 rounded-xl bg-surface-2" />
              </div>
            ) : authStatus === "unauthenticated" ? (
              <div className="space-y-4 rounded-xl border border-border-strong bg-surface-2/75 p-5">
                <div className="flex items-start gap-3.5">
                  <OpticalAperture size="sm" variant="ambient" />
                  <div className="space-y-1">
                    <h3 className="font-heading text-sm font-semibold text-foreground">
                      Authentication required for resumes
                    </h3>
                    <p className="text-xs leading-relaxed text-muted-foreground">
                      Uploaded resumes are strictly isolated per user account via JWT
                      authentication. Sign in or create an account to upload PDFs and
                      inspect extracted career fields.
                    </p>
                  </div>
                </div>

                {sessionMessage && (
                  <p className="rounded-lg border border-amber-500/35 bg-amber-500/10 px-3 py-2 text-xs text-amber-700 dark:text-amber-300">
                    {sessionMessage}
                  </p>
                )}

                <div className="flex flex-wrap gap-2">
                  <Link
                    href="/dashboard/resume-analyzer"
                    className={cn(
                      buttonVariants({ variant: "default", size: "sm" }),
                      "optical-interactive gap-1.5"
                    )}
                  >
                    Sign In &amp; Upload PDF
                    <ArrowRight className="size-3.5" />
                  </Link>
                  <Link
                    href="/dashboard/settings"
                    className={cn(
                      buttonVariants({ variant: "outline", size: "sm" }),
                      "border-border-strong bg-card"
                    )}
                  >
                    Session Settings
                  </Link>
                </div>
              </div>
            ) : resumesData?.error ? (
              <div className="space-y-3 rounded-xl border border-destructive/35 bg-destructive/10 p-4">
                <div className="flex items-start gap-2.5 text-sm text-destructive">
                  <AlertCircle className="mt-0.5 size-4 shrink-0" />
                  <div>
                    <p className="font-medium">Unable to load your resumes</p>
                    <p className="mt-0.5 text-xs opacity-90">{resumesData.error}</p>
                  </div>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setResumesNonce((n) => n + 1)}
                  className="border-destructive/40 bg-background/70"
                >
                  Retry
                </Button>
              </div>
            ) : resumesData && resumesData.items.length === 0 ? (
              <div className="flex flex-col items-center space-y-3 rounded-xl border border-dashed border-border-strong bg-surface-2/60 p-7 text-center">
                <OpticalAperture size="sm" variant="idle" />
                <div className="space-y-1">
                  <p className="font-heading text-sm font-medium text-foreground">
                    No resumes uploaded yet
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Upload a PDF resume (max 5 MB) to inspect PyMuPDF extraction coverage.
                  </p>
                </div>
                <Link
                  href="/dashboard/resume-analyzer"
                  className={cn(
                    buttonVariants({ variant: "default", size: "sm" }),
                    "optical-interactive gap-1.5"
                  )}
                >
                  <Upload className="size-3.5" />
                  Upload First Resume
                </Link>
              </div>
            ) : (
              <div className="divide-y divide-border/75 overflow-hidden rounded-xl border border-border bg-surface-2/35">
                {resumesData?.items.slice(0, 4).map((resume, idx) => (
                  <StaggerItem
                    key={resume.id}
                    index={idx}
                    stepMs={40}
                    maxDelayMs={160}
                    distance="sm"
                  >
                    <Link
                      href="/dashboard/resume-analyzer"
                      className="flex items-start justify-between gap-3 p-3.5 transition-colors hover:bg-surface-2/90"
                    >
                      <div className="min-w-0 space-y-1">
                        <p className="truncate font-heading text-sm font-medium text-foreground">
                          {resume.original_filename}
                        </p>
                        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 font-mono text-[11px] tabular-nums text-muted-foreground">
                          <span>{formatFileSize(resume.file_size_bytes)}</span>
                          <span>·</span>
                          <span>
                            {resume.page_count !== null
                              ? `${resume.page_count} ${resume.page_count === 1 ? "page" : "pages"}`
                              : "—"}
                          </span>
                          <span>·</span>
                          <span>{formatUploadDate(resume.uploaded_at)}</span>
                        </div>
                      </div>

                      <Badge
                        variant="outline"
                        className={cn(
                          "shrink-0 font-mono text-[10px] uppercase tracking-wider",
                          resume.processing_status === "completed"
                            ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                            : resume.processing_status === "failed"
                              ? "border-destructive/40 bg-destructive/10 text-destructive"
                              : "border-border-strong bg-card text-muted-foreground"
                        )}
                      >
                        {resume.processing_status}
                      </Badge>
                    </Link>
                  </StaggerItem>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Recessed Roadmap Strip */}
      <section
        aria-label="Upcoming intelligence milestones"
        className="space-y-4 border-t border-border/80 pt-6"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Layers className="size-4 text-muted-foreground" />
            <h2 className="font-heading text-sm font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              Upcoming Intelligence Milestones
            </h2>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded border border-border bg-surface-2 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
            <Database className="size-3" />
            Planned — Not Yet Implemented
          </span>
        </div>

        <div className="grid gap-px overflow-hidden rounded-2xl border border-border bg-border sm:grid-cols-3">
          {ROADMAP_MODULES.map((mod) => {
            const Icon = mod.icon;
            return (
              <Link
                key={mod.href}
                href={mod.href}
                className="group flex flex-col justify-between bg-card/75 p-4 transition-colors hover:bg-surface-2/85"
              >
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex size-8 items-center justify-center rounded-lg border border-border bg-surface-2 text-muted-foreground transition-colors group-hover:text-primary">
                      <Icon className="size-4" />
                    </div>
                    <Badge
                      variant="outline"
                      className="border-border-strong bg-surface-2 font-mono text-[10px] uppercase tracking-wider text-muted-foreground"
                    >
                      Planned
                    </Badge>
                  </div>
                  <h3 className="font-heading text-sm font-semibold text-foreground">
                    {mod.title}
                  </h3>
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    {mod.summary}
                  </p>
                </div>

                <span className="mt-4 inline-flex items-center gap-1 font-mono text-[11px] text-primary">
                  Inspect scope
                  <ArrowRight className="size-3 transition-transform group-hover:translate-x-0.5" />
                </span>
              </Link>
            );
          })}
        </div>
      </section>
    </div>
  );
}
