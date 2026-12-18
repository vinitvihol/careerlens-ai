"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  LogOut,
  RefreshCw,
  ServerCrash,
  UserCheck,
} from "lucide-react";

import {
  AnimatedNumber,
  OpticalAperture,
  StaggerItem,
} from "@/components/motion";
import { AuthGateCard } from "@/components/resume-analyzer/auth-gate-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/hooks/use-auth";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import {
  ApiClientError,
  fetchMatches,
  fetchMatchingHealth,
  fetchResumes,
} from "@/lib/api-client";
import type {
  MatchingEngineVersion,
  MatchingHealthResponse,
  MatchItemResponse,
  MatchListResponse,
} from "@/types/matching";
import type { ResumeSummaryResponse } from "@/types/resumes";
import { EngineStatusBanner } from "./engine-status-banner";
import { MatchCard } from "./match-card";
import { MatchDetailPanel } from "./match-detail-panel";
import { MatchFilters, type MatchFilterState } from "./match-filters";
import { ResumeSelectorBar } from "./resume-selector-bar";

const INITIAL_FILTERS: MatchFilterState = {
  q: "",
  location: "",
  employmentType: "",
  experienceLevel: "",
  minScore: "",
  sortBy: "relevance",
  includeSemantic: true,
  limit: 20,
};

function sortMatchItems(
  items: MatchItemResponse[],
  sortBy: MatchFilterState["sortBy"]
): MatchItemResponse[] {
  if (sortBy === "relevance") return items;
  const copy = [...items];
  copy.sort((a, b) => {
    if (sortBy === "skill_coverage") {
      return (
        (b.score_breakdown.skill_score ?? -1) -
        (a.score_breakdown.skill_score ?? -1)
      );
    }
    if (sortBy === "keyword_score") {
      return (
        (b.score_breakdown.keyword_score ?? -1) -
        (a.score_breakdown.keyword_score ?? -1)
      );
    }
    const timeA = a.job.posted_at ? Date.parse(a.job.posted_at) || 0 : 0;
    const timeB = b.job.posted_at ? Date.parse(b.job.posted_at) || 0 : 0;
    return timeB - timeA;
  });
  return copy;
}

export function JobMatchingWorkspace() {
  const {
    token,
    user,
    status: authStatus,
    sessionMessage,
    login,
    register,
    logout,
    handleUnauthorized,
  } = useAuth();

  // Keep JM-1 as the strict default engine; JM-3 is explicitly opt-in via UI switch.
  const [engineVersion, setEngineVersion] = useState<MatchingEngineVersion>("jm1");

  // Engine health telemetry keyed by engineVersion + healthNonce
  const [healthNonce, setHealthNonce] = useState(0);
  const [healthState, setHealthState] = useState<{
    resolvedKey: string | null;
    resolvedEngine: MatchingEngineVersion | null;
    data: MatchingHealthResponse | null;
    error: string | null;
  }>({
    resolvedKey: null,
    resolvedEngine: null,
    data: null,
    error: null,
  });

  const latestHealthRef = useRef<MatchingHealthResponse | null>(null);
  useEffect(() => {
    latestHealthRef.current =
      healthState.resolvedEngine === engineVersion ? healthState.data : null;
  }, [healthState, engineVersion]);

  // User resumes
  const [resumesNonce, setResumesNonce] = useState(0);
  const [resumesState, setResumesState] = useState<{
    resolvedKey: string | null;
    items: ResumeSummaryResponse[];
    error: string | null;
  }>({
    resolvedKey: null,
    items: [],
    error: null,
  });
  const [manualResumeSelection, setManualResumeSelection] = useState<{
    token: string;
    resumeId: string;
  } | null>(null);

  // Matching filters, pagination & selection
  const [filters, setFilters] = useState<MatchFilterState>(INITIAL_FILTERS);
  const [pagination, setPagination] = useState<{
    offset: number;
    signature: string;
  }>({ offset: 0, signature: "" });
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [matchNonce, setMatchNonce] = useState(0);
  const [matchState, setMatchState] = useState<{
    resolvedKey: string | null;
    resolvedEngineVersion: MatchingEngineVersion | null;
    resolvedResumeId: string | null;
    response: MatchListResponse | null;
    error: ApiClientError | null;
  }>({
    resolvedKey: null,
    resolvedEngineVersion: null,
    resolvedResumeId: null,
    response: null,
    error: null,
  });

  const currentHealthKey = `${engineVersion}|${healthNonce}`;

  // Fetch public /api/matching/health for the currently selected engine
  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const keyForCall = currentHealthKey;
    const engineForCall = engineVersion;

    fetchMatchingHealth({
      engineVersion: engineForCall,
      signal: controller.signal,
    })
      .then((data) => {
        if (!active) return;
        setHealthState({
          resolvedKey: keyForCall,
          resolvedEngine: engineForCall,
          data,
          error: null,
        });
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        setHealthState((prev) => ({
          resolvedKey: keyForCall,
          resolvedEngine: engineForCall,
          data: prev.resolvedEngine === engineForCall ? prev.data : null,
          error:
            err instanceof ApiClientError
              ? err.message
              : "Unable to check matching engine health.",
        }));
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [currentHealthKey, engineVersion]);

  // Fetch authenticated user's resumes
  const resumesKey =
    authStatus === "authenticated" && token ? `${token}|${resumesNonce}` : null;

  useEffect(() => {
    if (!resumesKey || !token) return;

    const controller = new AbortController();
    let active = true;
    const keyForCall = resumesKey;

    fetchResumes(token, { signal: controller.signal })
      .then((res) => {
        if (!active) return;
        setResumesState({
          resolvedKey: keyForCall,
          items: res.items,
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
          resolvedKey: keyForCall,
          items: [],
          error:
            err instanceof ApiClientError
              ? err.message
              : "Unable to load your resumes.",
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [resumesKey, token, handleUnauthorized]);

  const resumes = useMemo(
    () => (resumesKey && resumesState.resolvedKey === resumesKey ? resumesState.items : []),
    [resumesKey, resumesState]
  );
  const completedResumes = useMemo(
    () => resumes.filter((r) => r.processing_status === "completed"),
    [resumes]
  );

  // Derive active resume ID cleanly: respect manual user choice if valid, else newest completed.
  const selectedResumeId = useMemo(() => {
    if (
      token &&
      manualResumeSelection &&
      manualResumeSelection.token === token &&
      completedResumes.some((r) => r.id === manualResumeSelection.resumeId)
    ) {
      return manualResumeSelection.resumeId;
    }
    return completedResumes[0]?.id ?? null;
  }, [token, manualResumeSelection, completedResumes]);

  // Debounce text filters
  const textFilters = useMemo(
    () => ({ q: filters.q, location: filters.location }),
    [filters.q, filters.location]
  );
  const debouncedText = useDebouncedValue(textFilters, 350);

  const filterSignature = useMemo(
    () =>
      JSON.stringify({
        engineVersion,
        resumeId: selectedResumeId,
        ...debouncedText,
        employmentType: filters.employmentType,
        experienceLevel: filters.experienceLevel,
        minScore: filters.minScore,
        includeSemantic: filters.includeSemantic,
        limit: filters.limit,
      }),
    [
      engineVersion,
      selectedResumeId,
      debouncedText,
      filters.employmentType,
      filters.experienceLevel,
      filters.minScore,
      filters.includeSemantic,
      filters.limit,
    ]
  );

  const effectiveOffset =
    pagination.signature === filterSignature ? pagination.offset : 0;

  const currentMatchKey =
    authStatus === "authenticated" && token && selectedResumeId
      ? `${token}|${filterSignature}|offset:${effectiveOffset}|retry:${matchNonce}`
      : null;

  // Fetch /api/matches
  useEffect(() => {
    if (!currentMatchKey || !token || !selectedResumeId) return;

    const controller = new AbortController();
    let active = true;
    const keyForCall = currentMatchKey;
    const engineForCall = engineVersion;
    const resumeForCall = selectedResumeId;
    const parsedMinScore = filters.minScore
      ? Number.parseFloat(filters.minScore)
      : undefined;

    fetchMatches(
      {
        resume_id: resumeForCall,
        limit: filters.limit,
        offset: effectiveOffset,
        min_score:
          parsedMinScore !== undefined && Number.isFinite(parsedMinScore)
            ? parsedMinScore
            : undefined,
        q: debouncedText.q,
        location: debouncedText.location,
        employment_type: filters.employmentType,
        experience_level: filters.experienceLevel,
        include_semantic: filters.includeSemantic,
        engine_version: engineForCall,
      },
      token,
      { signal: controller.signal }
    )
      .then((res) => {
        if (!active) return;
        setMatchState({
          resolvedKey: keyForCall,
          resolvedEngineVersion: engineForCall,
          resolvedResumeId: resumeForCall,
          response: res,
          error: null,
        });
        // Avoid redundant health requests unless semantic state transitioned or engine health isn't loaded yet
        const prevHealth = latestHealthRef.current;
        if (
          !prevHealth ||
          prevHealth.engine_version !== engineForCall ||
          prevHealth.semantic_state !== res.semantic_state
        ) {
          setHealthNonce((n) => n + 1);
        }
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        if (err instanceof ApiClientError && err.statusCode === 401) {
          handleUnauthorized();
          return;
        }
        const clientError =
          err instanceof ApiClientError
            ? err
            : new ApiClientError("Unable to compute job matches.");
        setMatchState((prev) => ({
          resolvedKey: keyForCall,
          resolvedEngineVersion:
            prev.resolvedEngineVersion === engineForCall &&
            prev.resolvedResumeId === resumeForCall
              ? prev.resolvedEngineVersion
              : null,
          resolvedResumeId:
            prev.resolvedEngineVersion === engineForCall &&
            prev.resolvedResumeId === resumeForCall
              ? prev.resolvedResumeId
              : null,
          response:
            prev.resolvedEngineVersion === engineForCall &&
            prev.resolvedResumeId === resumeForCall
              ? prev.response
              : null,
          error: clientError,
        }));
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [
    currentMatchKey,
    token,
    selectedResumeId,
    engineVersion,
    filters.limit,
    filters.minScore,
    filters.employmentType,
    filters.experienceLevel,
    filters.includeSemantic,
    effectiveOffset,
    debouncedText.q,
    debouncedText.location,
    handleUnauthorized,
  ]);

  const activeFilterCount = useMemo(() => {
    let count = 0;
    if (filters.q.trim()) count += 1;
    if (filters.location.trim()) count += 1;
    if (filters.employmentType) count += 1;
    if (filters.experienceLevel) count += 1;
    if (filters.minScore) count += 1;
    if (!filters.includeSemantic) count += 1;
    return count;
  }, [filters]);

  const handleEngineVersionChange = useCallback(
    (nextVersion: MatchingEngineVersion) => {
      if (nextVersion === engineVersion) return;
      setEngineVersion(nextVersion);
      setPagination({ offset: 0, signature: "" });
      setSelectedJobId(null);
    },
    [engineVersion]
  );

  const handleFilterChange = useCallback((next: MatchFilterState) => {
    setFilters(next);
    setPagination({ offset: 0, signature: "" });
  }, []);

  const handleResetFilters = useCallback(() => {
    setFilters(INITIAL_FILTERS);
    setPagination({ offset: 0, signature: "" });
  }, []);

  const handleSelectResume = useCallback(
    (resumeId: string) => {
      if (token) {
        setManualResumeSelection({ token, resumeId });
      }
      setSelectedJobId(null);
      setPagination({ offset: 0, signature: "" });
    },
    [token]
  );

  const handleCloseDetail = useCallback(() => {
    setSelectedJobId(null);
  }, []);

  const healthLoading = healthState.resolvedKey !== currentHealthKey;
  const activeHealthData =
    healthState.resolvedEngine === engineVersion ? healthState.data : null;
  const activeHealthError =
    healthState.resolvedKey === currentHealthKey ||
    healthState.resolvedEngine === engineVersion
      ? healthState.error
      : null;

  const resumesLoading =
    authStatus === "authenticated" &&
    resumesKey !== null &&
    resumesState.resolvedKey !== resumesKey;
  const resumesError =
    resumesKey && resumesState.resolvedKey === resumesKey
      ? resumesState.error
      : null;

  const isMatching =
    currentMatchKey !== null && matchState.resolvedKey !== currentMatchKey;
  const matchError =
    currentMatchKey !== null && matchState.resolvedKey === currentMatchKey
      ? matchState.error
      : null;
  // Never show stale items belonging to a different engine or different resume
  const visibleMatchResponse =
    currentMatchKey !== null &&
    matchState.resolvedEngineVersion === engineVersion &&
    matchState.resolvedResumeId === selectedResumeId
      ? matchState.response
      : null;

  const sortedItems = useMemo(() => {
    if (!visibleMatchResponse) return [];
    return sortMatchItems(visibleMatchResponse.items, filters.sortBy);
  }, [visibleMatchResponse, filters.sortBy]);

  // Keep selectedJobId valid within current page
  const effectiveSelectedJobId = useMemo(() => {
    if (!selectedJobId) return null;
    if (sortedItems.some((item) => item.job.id === selectedJobId)) {
      return selectedJobId;
    }
    return null;
  }, [selectedJobId, sortedItems]);

  const totalResults = visibleMatchResponse?.total ?? 0;
  const currentLimit = visibleMatchResponse?.limit ?? filters.limit;
  const hasPrevious = effectiveOffset > 0;
  const hasNext = effectiveOffset + sortedItems.length < totalResults;
  const rangeStart = totalResults === 0 ? 0 : effectiveOffset + 1;
  const rangeEnd = effectiveOffset + sortedItems.length;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      {/* Editorial Workspace Header */}
      <header className="flex flex-col gap-4 border-b border-border/80 pb-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <OpticalAperture size="sm" variant="ambient" className="size-5" />
            <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-primary">
              Hybrid Matching Engine
            </span>
            <Badge
              variant="outline"
              className="border-primary/35 bg-primary/10 font-mono text-[10px] uppercase tracking-wider text-primary"
            >
              {engineVersion === "jm3"
                ? "JM-3 Stage 3 · ESCO/O*NET · Seniority"
                : "JM-1 Default · Skills · MiniLM · BM25"}
            </Badge>
          </div>

          <h1 className="font-heading text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            Job Matching
          </h1>

          <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
            Compare your parsed PDF resume against live PostgreSQL opportunities using
            canonical skill evidence, local{" "}
            <code className="font-mono text-xs text-foreground">all-MiniLM-L6-v2</code>{" "}
            semantic similarity, and BM25 keyword relevance
            {engineVersion === "jm3"
              ? " alongside ESCO/O*NET role-family and seniority alignment"
              : ""}
            . Scores are estimated job-relevance rankings — not ATS scores or hiring
            probabilities.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {authStatus === "authenticated" && user && (
            <div className="flex items-center gap-2 rounded-xl border border-border-strong bg-card px-3 py-1.5">
              <UserCheck className="size-3.5 text-[var(--brand-cyan)]" />
              <span className="max-w-[180px] truncate text-xs font-medium text-foreground">
                {user.full_name || user.email}
              </span>
              <button
                type="button"
                onClick={() => logout()}
                className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] text-muted-foreground transition-colors hover:bg-surface-2 hover:text-foreground"
                title="Sign out"
              >
                <LogOut className="size-3" />
                Sign out
              </button>
            </div>
          )}

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setHealthNonce((n) => n + 1);
              setResumesNonce((n) => n + 1);
              setMatchNonce((n) => n + 1);
            }}
            disabled={isMatching}
            className="gap-1.5 border-border-strong bg-card"
          >
            <RefreshCw className={isMatching ? "size-3.5 animate-spin" : "size-3.5"} />
            Refresh
          </Button>
        </div>
      </header>

      {/* Engine Switcher & Readiness Telemetry Banner */}
      <EngineStatusBanner
        engineVersion={engineVersion}
        onEngineVersionChange={handleEngineVersionChange}
        engineSwitchDisabled={authStatus === "checking"}
        health={activeHealthData}
        healthLoading={healthLoading}
        healthError={activeHealthError}
        activeSemanticState={visibleMatchResponse?.semantic_state}
        activeKeywordEngine={visibleMatchResponse?.keyword_engine}
        degradedMode={visibleMatchResponse?.degraded_mode}
        degradedReason={visibleMatchResponse?.degraded_reason}
        includeSemantic={filters.includeSemantic}
        isMatchingLoading={isMatching}
      />

      {/* Auth Gate or Authenticated Workspace */}
      {authStatus === "checking" ? (
        <div
          className="surface-optical flex min-h-[260px] flex-col items-center justify-center rounded-2xl border border-border bg-card p-8 text-center"
          aria-busy="true"
        >
          <OpticalAperture size="md" variant="scanning" className="mb-3" />
          <p className="font-heading text-sm font-medium text-foreground">
            Validating session...
          </p>
        </div>
      ) : authStatus === "unauthenticated" ? (
        <AuthGateCard
          sessionMessage={sessionMessage}
          onLogin={login}
          onRegister={register}
          badgeLabel="User-Isolated Matching"
          loginHeading="Sign in to match your resumes"
          registerHeading="Create account for Job Matching"
          description="Matching evaluates your privately stored PDF resumes against indexed PostgreSQL jobs. Sign in or create an account to select a completed resume."
        />
      ) : (
        <div className="space-y-6">
          <ResumeSelectorBar
            resumes={resumes}
            selectedResumeId={selectedResumeId}
            loading={resumesLoading}
            error={resumesError}
            onSelectResume={handleSelectResume}
            onRetry={() => setResumesNonce((n) => n + 1)}
          />

          {selectedResumeId && (
            <>
              <MatchFilters
                filters={filters}
                activeFilterCount={activeFilterCount}
                disabled={isMatching && !visibleMatchResponse && !matchError}
                onChange={handleFilterChange}
                onReset={handleResetFilters}
              />

              {/* Error Banner */}
              {matchError && (
                <div
                  role="alert"
                  className="flex flex-col items-start justify-between gap-3 rounded-2xl border border-destructive/40 bg-destructive/10 p-4 sm:flex-row sm:items-center"
                >
                  <div className="flex items-start gap-2.5 text-sm text-destructive">
                    <ServerCrash className="mt-0.5 size-4 shrink-0" />
                    <div>
                      <p className="font-medium">Unable to run job matching</p>
                      <p className="mt-0.5 text-xs opacity-90">{matchError.message}</p>
                    </div>
                  </div>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setMatchNonce((n) => n + 1)}
                    className="shrink-0 border-destructive/40 bg-background/70"
                  >
                    Retry
                  </Button>
                </div>
              )}

              {/* Asymmetric 7/5 Match Ledger + Detail Dossier */}
              <div className="grid items-start gap-6 lg:grid-cols-12">
                <section
                  aria-label="Ranked job matches"
                  className="surface-optical overflow-hidden rounded-2xl border border-border-strong/75 bg-card lg:col-span-7"
                >
                  {/* Ledger Header */}
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/80 bg-surface-2/45 px-4 py-3 sm:px-5">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                        Ranked Opportunities
                      </span>
                      {visibleMatchResponse && (
                        <Badge
                          variant="outline"
                          className="border-primary/35 bg-primary/10 font-mono text-[10px] tabular-nums text-primary"
                        >
                          <AnimatedNumber value={totalResults} />{" "}
                          {totalResults === 1 ? "match" : "matches"}
                        </Badge>
                      )}
                    </div>
                    <span className="font-mono text-[11px] text-muted-foreground">
                      {totalResults > 0
                        ? `Showing ${rangeStart}–${rangeEnd} of ${totalResults}`
                        : "0 results"}
                    </span>
                  </div>

                  {/* Body States */}
                  {isMatching && !visibleMatchResponse ? (
                    <div className="space-y-3 p-4 sm:p-5" aria-busy="true">
                      <div className="flex items-center gap-3 rounded-xl border border-primary/25 bg-primary/5 p-3 text-xs text-primary">
                        <OpticalAperture size="sm" variant="scanning" className="size-5" />
                        <span>
                          {filters.includeSemantic &&
                          activeHealthData?.semantic_state === "not_loaded"
                            ? `Computing ${engineVersion.toUpperCase()} signals and initializing local all-MiniLM-L6-v2 on CPU (cold first run may take several seconds; warm hybrid queries average ~1s)...`
                            : `Computing ${engineVersion.toUpperCase()} relevance estimates against PostgreSQL jobs (warm hybrid ranking ~1s)...`}
                        </span>
                      </div>
                      {[0, 1, 2, 3].map((idx) => (
                        <div
                          key={idx}
                          className="optical-shimmer h-28 rounded-xl border border-border bg-surface-2/60"
                        />
                      ))}
                    </div>
                  ) : sortedItems.length === 0 ? (
                    <div className="flex flex-col items-center justify-center p-10 text-center">
                      <OpticalAperture size="md" variant="idle" className="mb-3" />
                      <h2 className="font-heading text-base font-semibold text-foreground">
                        No matching jobs found
                      </h2>
                      <p className="mt-1 max-w-sm text-xs leading-relaxed text-muted-foreground">
                        {activeFilterCount > 0
                          ? "Try clearing your search query, lowering the minimum relevance filter, or widening location/type filters."
                          : "No job listings are currently indexed in PostgreSQL."}
                      </p>
                      {activeFilterCount > 0 && (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={handleResetFilters}
                          className="mt-4"
                        >
                          Reset All Filters
                        </Button>
                      )}
                    </div>
                  ) : (
                    <div className="relative">
                      {isMatching && (
                        <div className="flex items-center gap-2 border-b border-border/75 bg-primary/5 px-4 py-2 text-xs text-primary">
                          <OpticalAperture size="sm" variant="scanning" className="size-4" />
                          <span>Updating {engineVersion.toUpperCase()} ranked matches...</span>
                        </div>
                      )}
                      <div className="divide-y divide-border/75">
                        {sortedItems.map((item, idx) => (
                          <StaggerItem
                            key={item.job.id}
                            index={idx}
                            stepMs={35}
                            maxDelayMs={175}
                            distance="sm"
                          >
                            <MatchCard
                              item={item}
                              rank={effectiveOffset + idx + 1}
                              isSelected={effectiveSelectedJobId === item.job.id}
                              onSelect={(jobId) => setSelectedJobId(jobId)}
                            />
                          </StaggerItem>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Pagination Footer */}
                  {totalResults > 0 && (
                    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/80 bg-surface-2/40 px-4 py-3 sm:px-5">
                      <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
                        Page {Math.floor(effectiveOffset / currentLimit) + 1} of{" "}
                        {Math.max(1, Math.ceil(totalResults / currentLimit))}
                      </span>
                      <div className="flex items-center gap-2">
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={!hasPrevious || isMatching}
                          onClick={() =>
                            setPagination({
                              offset: Math.max(0, effectiveOffset - currentLimit),
                              signature: filterSignature,
                            })
                          }
                          className="h-8 gap-1 border-border-strong bg-card px-2.5 text-xs"
                        >
                          <ChevronLeft className="size-3.5" />
                          Previous
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={!hasNext || isMatching}
                          onClick={() =>
                            setPagination({
                              offset: effectiveOffset + currentLimit,
                              signature: filterSignature,
                            })
                          }
                          className="h-8 gap-1 border-border-strong bg-card px-2.5 text-xs"
                        >
                          Next
                          <ChevronRight className="size-3.5" />
                        </Button>
                      </div>
                    </div>
                  )}
                </section>

                {/* Right Column: Match Detail Dossier */}
                <div className="lg:col-span-5">
                  <MatchDetailPanel
                    jobId={effectiveSelectedJobId}
                    resumeId={selectedResumeId}
                    token={token}
                    engineVersion={engineVersion}
                    includeSemantic={filters.includeSemantic}
                    totalMatchedCount={totalResults}
                    onUnauthorized={handleUnauthorized}
                    onClose={handleCloseDetail}
                  />
                </div>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
