"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Loader2,
  RefreshCw,
  ServerCrash,
} from "lucide-react";

import {
  AnimatedNumber,
  OpticalAperture,
  StaggerItem,
} from "@/components/motion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { ApiClientError, fetchJobs } from "@/lib/api-client";
import { getApiBaseUrl } from "@/lib/env";
import { cn } from "cn";
import type { JobListResponse } from "@/types/jobs";
import { JobCard } from "./job-card";
import { JobDetailPanel } from "./job-detail-panel";
import { JobFilters, type JobFilterState } from "./job-filters";

const INITIAL_FILTERS: JobFilterState = {
  q: "",
  title: "",
  company: "",
  location: "",
  experienceLevel: "",
  employmentType: "",
  skills: [],
  sortBy: "posted_at",
  sortOrder: "desc",
  limit: 20,
};

type FetchReason = "initial" | "filter" | "page" | "retry";

export function JobDiscoveryWorkspace() {
  const [filters, setFilters] = useState<JobFilterState>(INITIAL_FILTERS);
  const [pagination, setPagination] = useState<{
    offset: number;
    filterSignature: string;
  }>({ offset: 0, filterSignature: "" });

  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [fetchState, setFetchState] = useState<{
    resolvedKey: string | null;
    response: JobListResponse | null;
    error: ApiClientError | null;
  }>({
    resolvedKey: null,
    response: null,
    error: null,
  });
  const [fetchReason, setFetchReason] = useState<FetchReason>("initial");
  const [retryNonce, setRetryNonce] = useState(0);

  // Debounce text-based filters so typing triggers one clean backend query.
  const textFilters = useMemo(
    () => ({
      q: filters.q,
      title: filters.title,
      company: filters.company,
      location: filters.location,
    }),
    [filters.q, filters.title, filters.company, filters.location]
  );
  const debouncedText = useDebouncedValue(textFilters, 350);

  const currentFilterSignature = useMemo(
    () =>
      JSON.stringify({
        ...debouncedText,
        experienceLevel: filters.experienceLevel,
        employmentType: filters.employmentType,
        skills: filters.skills,
        sortBy: filters.sortBy,
        sortOrder: filters.sortOrder,
        limit: filters.limit,
      }),
    [
      debouncedText,
      filters.experienceLevel,
      filters.employmentType,
      filters.skills,
      filters.sortBy,
      filters.sortOrder,
      filters.limit,
    ]
  );

  const effectiveOffset =
    pagination.filterSignature === currentFilterSignature ? pagination.offset : 0;

  const currentRequestKey = useMemo(
    () => `${currentFilterSignature}|offset:${effectiveOffset}|retry:${retryNonce}`,
    [currentFilterSignature, effectiveOffset, retryNonce]
  );

  const activeFilterCount = useMemo(() => {
    let count = 0;
    if (filters.q.trim()) count += 1;
    if (filters.title.trim()) count += 1;
    if (filters.company.trim()) count += 1;
    if (filters.location.trim()) count += 1;
    if (filters.experienceLevel.trim()) count += 1;
    if (filters.employmentType.trim()) count += 1;
    if (filters.skills.length > 0) count += filters.skills.length;
    return count;
  }, [filters]);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const requestKeyForCall = currentRequestKey;

    fetchJobs(
      {
        q: debouncedText.q,
        title: debouncedText.title,
        company: debouncedText.company,
        location: debouncedText.location,
        experience_level: filters.experienceLevel,
        employment_type: filters.employmentType,
        skills: filters.skills,
        limit: filters.limit,
        offset: effectiveOffset,
        sort_by: filters.sortBy,
        sort_order: filters.sortOrder,
      },
      { signal: controller.signal }
    )
      .then((data) => {
        if (!active) return;
        setFetchState({
          resolvedKey: requestKeyForCall,
          response: data,
          error: null,
        });
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        const clientError =
          err instanceof ApiClientError
            ? err
            : new ApiClientError("Unable to reach backend API.");
        setFetchState((prev) => ({
          resolvedKey: requestKeyForCall,
          response: prev.response,
          error: clientError,
        }));
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [
    currentRequestKey,
    debouncedText,
    filters.experienceLevel,
    filters.employmentType,
    filters.skills,
    filters.sortBy,
    filters.sortOrder,
    filters.limit,
    effectiveOffset,
  ]);

  const handleUpdateFilters = useCallback((patch: Partial<JobFilterState>) => {
    setFetchReason("filter");
    setFilters((prev) => ({ ...prev, ...patch }));
  }, []);

  const handleToggleSkillFilter = useCallback((skill: string) => {
    setFetchReason("filter");
    setFilters((prev) => {
      const exists = prev.skills.some(
        (s) => s.toLowerCase() === skill.toLowerCase()
      );
      return {
        ...prev,
        skills: exists
          ? prev.skills.filter((s) => s.toLowerCase() !== skill.toLowerCase())
          : [...prev.skills, skill],
      };
    });
  }, []);

  const handleResetFilters = useCallback(() => {
    setFetchReason("filter");
    setFilters(INITIAL_FILTERS);
    setPagination({ offset: 0, filterSignature: "" });
  }, []);

  const handlePageChange = useCallback(
    (nextOffset: number) => {
      setFetchReason("page");
      setPagination({
        offset: Math.max(0, nextOffset),
        filterSignature: currentFilterSignature,
      });
    },
    [currentFilterSignature]
  );

  const handleRetry = useCallback(() => {
    setFetchReason("retry");
    setRetryNonce((n) => n + 1);
  }, []);

  const isLoading = fetchState.resolvedKey !== currentRequestKey;
  const response = fetchState.response;
  const error =
    fetchState.resolvedKey === currentRequestKey ? fetchState.error : null;

  const items = response?.items ?? [];
  const total = response?.total ?? 0;
  const pageSize = response?.limit ?? filters.limit;
  const currentPage = Math.floor(effectiveOffset / pageSize) + 1;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const rangeStart = total === 0 ? 0 : effectiveOffset + 1;
  const rangeEnd = Math.min(effectiveOffset + items.length, total);

  const isInitialLoading = isLoading && response === null && error === null;
  const isSearching = isLoading && response !== null && fetchReason === "filter";
  const isPaginating = isLoading && response !== null && fetchReason === "page";
  const isApiUnavailable = error !== null && error.statusCode === null;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      {/* Editorial Command Header */}
      <header className="flex flex-col gap-5 border-b border-border/80 pb-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-[0.18em] text-primary">
              <span className="size-1.5 rounded-full bg-primary" />
              Opportunity Intelligence
            </span>
            <Badge
              variant="outline"
              className="border-border-strong bg-surface-2 font-mono text-[10px] uppercase tracking-wider text-muted-foreground"
            >
              PostgreSQL · GET /api/jobs
            </Badge>
          </div>

          <h1 className="font-heading text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            Job Discovery
          </h1>

          <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
            Explore indexed roles persisted in PostgreSQL with debounced server-side
            keyword search, structured skill filters, sorting, and live role dossiers.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {!isInitialLoading && !error && (
            <div className="inline-flex items-center gap-2 rounded-lg border border-border-strong bg-surface-2 px-3 py-1.5 text-xs text-muted-foreground">
              <span className="font-mono text-[10px] uppercase tracking-wider">
                Indexed
              </span>
              <span className="font-mono font-semibold text-foreground">
                <AnimatedNumber value={total} />
              </span>
              <span>{total === 1 ? "role" : "roles"}</span>
            </div>
          )}

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleRetry}
            disabled={isLoading}
            className="gap-1.5 border-border-strong bg-surface-2 hover:bg-surface-3"
          >
            <RefreshCw className={cn("size-3.5", isLoading && "animate-spin")} />
            Refresh
          </Button>
        </div>
      </header>

      {/* Hero Command Search & Collapsible Filters */}
      <JobFilters
        filters={filters}
        isSearching={isSearching}
        activeFilterCount={activeFilterCount}
        onUpdate={handleUpdateFilters}
        onReset={handleResetFilters}
      />

      {/* Main Content */}
      {isInitialLoading ? (
        <div
          className="grid items-start gap-6 lg:grid-cols-12"
          aria-label="Initial loading state"
          aria-busy="true"
        >
          <div className="surface-optical overflow-hidden rounded-2xl border border-border-strong/75 bg-card lg:col-span-7">
            <div className="flex items-center justify-between border-b border-border/80 px-5 py-3.5">
              <span className="font-mono text-xs text-muted-foreground">
                Querying PostgreSQL catalog...
              </span>
              <OpticalAperture size="sm" variant="scanning" />
            </div>
            <div className="divide-y divide-border/70">
              {Array.from({ length: 4 }).map((_, index) => (
                <div key={index} className="space-y-3 p-5">
                  <div className="optical-shimmer h-5 w-2/3 rounded bg-surface-2" />
                  <div className="optical-shimmer h-3.5 w-1/3 rounded bg-surface-2" />
                  <div className="flex gap-2">
                    <div className="optical-shimmer h-5 w-20 rounded-md bg-surface-2" />
                    <div className="optical-shimmer h-5 w-24 rounded-md bg-surface-2" />
                    <div className="optical-shimmer h-5 w-16 rounded-md bg-surface-2" />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="surface-optical hidden space-y-4 rounded-2xl border border-border-strong/75 bg-card p-6 lg:col-span-5 lg:block">
            <div className="optical-shimmer h-6 w-1/2 rounded bg-surface-2" />
            <div className="optical-shimmer h-4 w-full rounded bg-surface-2" />
            <div className="optical-shimmer h-4 w-5/6 rounded bg-surface-2" />
          </div>
        </div>
      ) : error ? (
        <div
          role="alert"
          className="surface-optical rounded-2xl border border-destructive/40 bg-destructive/5 p-6"
        >
          <div className="flex items-start gap-3.5">
            {isApiUnavailable ? (
              <ServerCrash className="mt-0.5 size-5 shrink-0 text-destructive" />
            ) : (
              <AlertTriangle className="mt-0.5 size-5 shrink-0 text-destructive" />
            )}
            <div className="space-y-2">
              <h2 className="font-heading text-base font-semibold text-foreground">
                {isApiUnavailable
                  ? "Backend API unavailable"
                  : `Request failed (HTTP ${error.statusCode})`}
              </h2>
              <p className="text-sm leading-relaxed text-muted-foreground">
                {error.message}
              </p>
              {isApiUnavailable && (
                <p className="text-xs text-muted-foreground">
                  Configured endpoint:{" "}
                  <code className="font-mono text-foreground">
                    {getApiBaseUrl()}/api/jobs
                  </code>
                  . Ensure the FastAPI server and PostgreSQL are running.
                </p>
              )}
              <div className="pt-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleRetry}
                  className="gap-1.5 border-border-strong bg-background"
                >
                  <RefreshCw className="size-3.5" />
                  Retry request
                </Button>
              </div>
            </div>
          </div>
        </div>
      ) : items.length === 0 ? (
        <div className="surface-optical flex flex-col items-center rounded-2xl border border-dashed border-border-strong/80 bg-card/60 p-10 text-center">
          <OpticalAperture size="md" variant="idle" className="mb-3.5" />
          <h2 className="font-heading text-base font-semibold text-foreground">
            {activeFilterCount > 0
              ? "No jobs match your current filters"
              : "No jobs ingested in PostgreSQL yet"}
          </h2>
          <p className="mx-auto mt-1.5 max-w-md text-sm leading-relaxed text-muted-foreground">
            {activeFilterCount > 0
              ? "Adjust or clear your keyword, location, experience, or skill filters to widen the search."
              : "The backend API responded cleanly with 0 listings. Use scripts/ingest_jobs.py to import real job opportunities into PostgreSQL."}
          </p>
          {activeFilterCount > 0 && (
            <div className="mt-4">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleResetFilters}
                className="border-border-strong bg-surface-2 hover:bg-surface-3"
              >
                Reset all filters
              </Button>
            </div>
          )}
        </div>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-12">
          {/* Left Column: Opportunity Ledger */}
          <div className="surface-optical overflow-hidden rounded-2xl border border-border-strong/75 bg-card lg:col-span-7">
            {/* Ledger Telemetry Bar */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/80 bg-surface-2/40 px-4 py-3 text-xs text-muted-foreground sm:px-5">
              <span>
                Showing{" "}
                <strong className="font-mono tabular-nums text-foreground">
                  {rangeStart}–{rangeEnd}
                </strong>{" "}
                of{" "}
                <strong className="font-mono tabular-nums text-foreground">
                  {total}
                </strong>{" "}
                {total === 1 ? "job" : "jobs"}
              </span>

              {isSearching || isPaginating ? (
                <span className="inline-flex items-center gap-1.5 font-mono text-[11px] text-primary">
                  <Loader2 className="size-3 animate-spin" />
                  {isPaginating ? "Loading page..." : "Searching PostgreSQL..."}
                </span>
              ) : (
                <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
                  Page {currentPage} of {totalPages}
                </span>
              )}
            </div>

            {/* Subtle indeterminate optical bar when querying */}
            {(isSearching || isPaginating) && (
              <div aria-hidden="true" className="optical-shimmer h-[2px] w-full bg-primary/25" />
            )}

            {/* Ledger Rows */}
            <div
              className={cn(
                "divide-y divide-border/70 transition-opacity duration-150",
                (isSearching || isPaginating) && "opacity-65"
              )}
            >
              {items.map((job, index) => (
                <StaggerItem
                  key={job.id}
                  index={index}
                  stepMs={30}
                  maxDelayMs={210}
                  distance="sm"
                >
                  <JobCard
                    job={job}
                    isSelected={selectedJobId === job.id}
                    onSelect={(id) => setSelectedJobId(id)}
                  />
                </StaggerItem>
              ))}
            </div>

            {/* Integrated Pagination Footer */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/80 bg-surface-2/35 px-4 py-3 sm:px-5">
              <p className="font-mono text-xs tabular-nums text-muted-foreground">
                Page <strong className="text-foreground">{currentPage}</strong> of{" "}
                <strong className="text-foreground">{totalPages}</strong>
              </p>

              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={effectiveOffset <= 0 || isLoading}
                  onClick={() => handlePageChange(effectiveOffset - pageSize)}
                  className="gap-1 border-border-strong bg-surface-2 hover:bg-surface-3"
                >
                  <ChevronLeft className="size-3.5" />
                  Previous
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={effectiveOffset + items.length >= total || isLoading}
                  onClick={() => handlePageChange(effectiveOffset + pageSize)}
                  className="gap-1 border-border-strong bg-surface-2 hover:bg-surface-3"
                >
                  Next
                  <ChevronRight className="size-3.5" />
                </Button>
              </div>
            </div>
          </div>

          {/* Right Column: Sticky Opportunity Dossier (Desktop) / Sheet (Mobile) */}
          <div className="lg:col-span-5">
            <JobDetailPanel
              jobId={selectedJobId}
              totalCatalogCount={total}
              activeSkills={filters.skills}
              onToggleSkillFilter={handleToggleSkillFilter}
              onClose={() => setSelectedJobId(null)}
            />
          </div>
        </div>
      )}
    </div>
  );
}
