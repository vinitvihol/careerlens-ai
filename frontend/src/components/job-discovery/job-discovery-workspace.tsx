"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Compass,
  Database,
  Loader2,
  RefreshCw,
  ServerCrash,
} from "lucide-react";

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
    if (filters.skills.length > 0) count += 1;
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
      {/* Header banner */}
      <div className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-border bg-card p-5 sm:p-6">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant="outline"
              className="border-primary/35 bg-primary/10 text-primary"
            >
              <Database className="mr-1 size-3" />
              Live PostgreSQL Catalog
            </Badge>
            <Badge
              variant="outline"
              className="border-[var(--brand-cyan)]/35 bg-[var(--brand-cyan)]/10 text-[var(--brand-cyan)]"
            >
              GET /api/jobs
            </Badge>
          </div>
          <h2 className="text-2xl font-semibold tracking-tight text-foreground">
            Job Discovery
          </h2>
          <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
            Search and filter real job listings persisted in PostgreSQL with server-side keyword search, skills matching, sorting, and pagination.
          </p>
        </div>

        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={handleRetry}
          disabled={isLoading}
          className="gap-1.5"
        >
          <RefreshCw className={cn("size-3.5", isLoading && "animate-spin")} />
          Refresh
        </Button>
      </div>

      {/* Filter & search controls */}
      <JobFilters
        filters={filters}
        isSearching={isSearching}
        activeFilterCount={activeFilterCount}
        onUpdate={handleUpdateFilters}
        onReset={handleResetFilters}
      />

      {/* Status bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
        <div>
          {isInitialLoading ? (
            <span>Loading job catalog from backend API...</span>
          ) : error ? (
            <span className="text-destructive">Unable to retrieve job listings</span>
          ) : (
            <span>
              Showing <strong className="text-foreground">{rangeStart}</strong>–
              <strong className="text-foreground">{rangeEnd}</strong> of{" "}
              <strong className="text-foreground">{total}</strong>{" "}
              {total === 1 ? "job" : "jobs"}
            </span>
          )}
        </div>

        {(isSearching || isPaginating) && (
          <span className="inline-flex items-center gap-1.5 text-primary">
            <Loader2 className="size-3.5 animate-spin" />
            {isPaginating ? "Loading page..." : "Searching backend..."}
          </span>
        )}
      </div>

      {/* Main content */}
      {isInitialLoading ? (
        <div
          className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_440px]"
          aria-label="Initial loading state"
        >
          <div className="space-y-3">
            {Array.from({ length: 4 }).map((_, index) => (
              <div
                key={index}
                className="space-y-3 rounded-xl border border-border bg-card p-5"
              >
                <div className="h-5 w-2/3 animate-pulse rounded bg-muted" />
                <div className="h-4 w-1/3 animate-pulse rounded bg-muted" />
                <div className="flex gap-2">
                  <div className="h-5 w-20 animate-pulse rounded-full bg-muted" />
                  <div className="h-5 w-24 animate-pulse rounded-full bg-muted" />
                  <div className="h-5 w-16 animate-pulse rounded-full bg-muted" />
                </div>
              </div>
            ))}
          </div>
          <div className="hidden rounded-xl border border-border bg-card/50 p-6 xl:block">
            <div className="h-6 w-1/2 animate-pulse rounded bg-muted" />
            <div className="mt-4 h-4 w-full animate-pulse rounded bg-muted" />
            <div className="mt-2 h-4 w-5/6 animate-pulse rounded bg-muted" />
          </div>
        </div>
      ) : error ? (
        <div
          role="alert"
          className="rounded-xl border border-destructive/40 bg-destructive/5 p-6"
        >
          <div className="flex items-start gap-3">
            {isApiUnavailable ? (
              <ServerCrash className="mt-0.5 size-5 shrink-0 text-destructive" />
            ) : (
              <AlertTriangle className="mt-0.5 size-5 shrink-0 text-destructive" />
            )}
            <div className="space-y-2">
              <h3 className="text-base font-semibold text-foreground">
                {isApiUnavailable
                  ? "Backend API unavailable"
                  : `Request failed (HTTP ${error.statusCode})`}
              </h3>
              <p className="text-sm leading-relaxed text-muted-foreground">
                {error.message}
              </p>
              {isApiUnavailable && (
                <p className="text-xs text-muted-foreground">
                  Configured endpoint: <code className="text-foreground">{getApiBaseUrl()}/api/jobs</code>. Ensure the FastAPI server and PostgreSQL are running.
                </p>
              )}
              <div className="pt-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleRetry}
                  className="gap-1.5"
                >
                  <RefreshCw className="size-3.5" />
                  Retry request
                </Button>
              </div>
            </div>
          </div>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border bg-card/50 p-10 text-center">
          <Compass className="mx-auto mb-3 size-9 text-muted-foreground/70" />
          <h3 className="text-base font-semibold text-foreground">
            {activeFilterCount > 0
              ? "No jobs match your current filters"
              : "No jobs ingested in PostgreSQL yet"}
          </h3>
          <p className="mx-auto mt-1.5 max-w-md text-sm leading-relaxed text-muted-foreground">
            {activeFilterCount > 0
              ? "Try adjusting or clearing your keyword, location, experience, or skill filters."
              : "The backend API responded cleanly with 0 listings. Use scripts/ingest_jobs.py to import real job opportunities into PostgreSQL."}
          </p>
          {activeFilterCount > 0 && (
            <div className="mt-4">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleResetFilters}
              >
                Reset all filters
              </Button>
            </div>
          )}
        </div>
      ) : (
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_440px]">
          <div className="space-y-4">
            <div
              className={cn(
                "space-y-3 transition-opacity duration-150",
                (isSearching || isPaginating) && "opacity-60"
              )}
            >
              {items.map((job) => (
                <JobCard
                  key={job.id}
                  job={job}
                  isSelected={selectedJobId === job.id}
                  onSelect={(id) => setSelectedJobId(id)}
                />
              ))}
            </div>

            {/* Server-side pagination */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-card px-4 py-3">
              <p className="text-xs text-muted-foreground">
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
                  className="gap-1"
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
                  className="gap-1"
                >
                  Next
                  <ChevronRight className="size-3.5" />
                </Button>
              </div>
            </div>
          </div>

          <JobDetailPanel
            jobId={selectedJobId}
            onClose={() => setSelectedJobId(null)}
          />
        </div>
      )}
    </div>
  );
}
