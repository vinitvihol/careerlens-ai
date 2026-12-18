"use client";

import { AlertTriangle, CheckCircle2, Cpu, Info, Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "cn";
import type {
  ComponentWeights,
  MatchingEngineVersion,
  MatchingHealthResponse,
  SemanticEngineState,
} from "@/types/matching";

interface EngineStatusBannerProps {
  engineVersion: MatchingEngineVersion;
  onEngineVersionChange: (version: MatchingEngineVersion) => void;
  engineSwitchDisabled?: boolean;
  health: MatchingHealthResponse | null;
  healthLoading: boolean;
  healthError: string | null;
  activeSemanticState?: SemanticEngineState | string | null;
  activeKeywordEngine?: string | null;
  degradedMode?: boolean;
  degradedReason?: string | null;
  includeSemantic?: boolean;
  isMatchingLoading?: boolean;
}

interface SemanticMeta {
  label: string;
  detail: string;
  toneClass: string;
}

function getSemanticMeta(
  state: string,
  modelId: string,
  cachedCount: number,
  includeSemantic: boolean,
  isMatchingLoading: boolean
): SemanticMeta {
  if (!includeSemantic) {
    return {
      label: "Deterministic Mode",
      detail:
        "Semantic similarity skipped by filter; weights re-normalized across active deterministic signals.",
      toneClass: "border-border-strong bg-surface-2 text-foreground/90",
    };
  }

  if (isMatchingLoading && state === "not_loaded") {
    return {
      label: "Loading Model",
      detail: `Initializing ${modelId} on CPU for semantic similarity...`,
      toneClass: "border-primary/35 bg-primary/10 text-primary",
    };
  }

  switch (state) {
    case "ready":
      return {
        label: "Semantic Ready",
        detail: `${modelId} active on CPU (${cachedCount} job embeddings cached).`,
        toneClass:
          "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
      };
    case "loading":
      return {
        label: "Loading Model",
        detail: `Loading ${modelId} on CPU...`,
        toneClass: "border-primary/35 bg-primary/10 text-primary",
      };
    case "not_loaded":
      return {
        label: "Semantic Not Loaded",
        detail: `${modelId} loads lazily on demand on the first hybrid match request.`,
        toneClass:
          "border-[var(--brand-cyan)]/35 bg-[var(--brand-cyan)]/10 text-[var(--brand-cyan)]",
      };
    case "disabled":
      return {
        label: "Semantic Disabled",
        detail:
          "Disabled in backend configuration; running deterministic matching signals.",
        toneClass: "border-border-strong bg-surface-2 text-muted-foreground",
      };
    case "unavailable":
      return {
        label: "Semantic Unavailable",
        detail:
          "Local semantic model unavailable; degraded deterministic matching active.",
        toneClass:
          "border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300",
      };
    default:
      return {
        label: `State: ${state}`,
        detail: modelId,
        toneClass: "border-border-strong bg-surface-2 text-muted-foreground",
      };
  }
}

function formatWeightSummary(
  weights: ComponentWeights | undefined,
  engineVersion: MatchingEngineVersion
): string {
  if (!weights) return "";
  if (engineVersion === "jm3" || weights.occupation > 0 || weights.seniority > 0) {
    return `Weights: ${Math.round(weights.skill * 100)}/${Math.round(
      weights.semantic * 100
    )}/${Math.round(weights.keyword * 100)}/${Math.round(
      weights.occupation * 100
    )}/${Math.round(weights.seniority * 100)}%`;
  }
  return `Weights: ${Math.round(weights.skill * 100)}/${Math.round(
    weights.semantic * 100
  )}/${Math.round(weights.keyword * 100)}%`;
}

export function EngineStatusBanner({
  engineVersion,
  onEngineVersionChange,
  engineSwitchDisabled = false,
  health,
  healthLoading,
  healthError,
  activeSemanticState,
  activeKeywordEngine,
  degradedMode = false,
  degradedReason = null,
  includeSemantic = true,
  isMatchingLoading = false,
}: EngineStatusBannerProps) {
  const effectiveSemanticState =
    activeSemanticState ?? health?.semantic_state ?? "not_loaded";
  const effectiveKeywordEngine =
    activeKeywordEngine ?? health?.keyword_engine ?? "bm25s";
  const modelId =
    health?.semantic_model_id ?? "sentence-transformers/all-MiniLM-L6-v2";
  const cachedCount = health?.cached_job_embeddings ?? 0;

  const semanticMeta = getSemanticMeta(
    effectiveSemanticState,
    modelId,
    cachedCount,
    includeSemantic,
    isMatchingLoading
  );

  const showDegradedBanner =
    degradedMode ||
    health?.degraded_mode ||
    effectiveSemanticState === "unavailable";
  const effectiveReason =
    degradedReason ??
    health?.degraded_reason ??
    (effectiveSemanticState === "unavailable"
      ? "Semantic embeddings unavailable; weights re-normalized across active deterministic signals."
      : null);

  const weightSummary = formatWeightSummary(health?.default_weights, engineVersion);

  return (
    <div className="space-y-2.5">
      <div className="surface-optical flex flex-col gap-3.5 rounded-xl border border-border-strong/75 bg-card px-4 py-3.5">
        {/* Top Row: Engine Switcher + Disclaimers */}
        <div className="flex flex-col justify-between gap-3 border-b border-border/70 pb-3 sm:flex-row sm:items-center">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              Matching Engine
            </span>
            <div
              role="radiogroup"
              aria-label="Matching engine version"
              className="inline-flex rounded-xl border border-border-strong bg-surface-2 p-0.5"
            >
              {(
                [
                  {
                    id: "jm1" as const,
                    label: "JM-1 · Default",
                    hint: "Baseline: Skills + MiniLM + BM25",
                  },
                  {
                    id: "jm3" as const,
                    label: "JM-3 · Stage 3",
                    hint: "ESCO/O*NET + Seniority + Explanations",
                  },
                ] as const
              ).map((option) => {
                const selected = engineVersion === option.id;
                return (
                  <button
                    key={option.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    tabIndex={selected ? 0 : -1}
                    disabled={engineSwitchDisabled}
                    onClick={() => onEngineVersionChange(option.id)}
                    onKeyDown={(event) => {
                      if (
                        event.key === "ArrowLeft" ||
                        event.key === "ArrowRight" ||
                        event.key === "ArrowUp" ||
                        event.key === "ArrowDown"
                      ) {
                        event.preventDefault();
                        const nextId: MatchingEngineVersion =
                          option.id === "jm1" ? "jm3" : "jm1";
                        onEngineVersionChange(nextId);
                      }
                    }}
                    title={option.hint}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-mono text-[11px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 disabled:cursor-not-allowed disabled:opacity-60",
                      selected
                        ? "bg-primary text-primary-foreground shadow-xs"
                        : "text-muted-foreground hover:text-foreground"
                    )}
                  >
                    <span>{option.label}</span>
                  </button>
                );
              })}
            </div>
            <span className="hidden text-[11px] text-muted-foreground lg:inline">
              {engineVersion === "jm3"
                ? "ESCO/O*NET Skills · Occupation · Seniority · Structured Rationales"
                : "Default baseline (Skills + MiniLM + BM25)"}
            </span>
          </div>

          <div className="flex shrink-0 items-center gap-1.5 font-mono text-[11px] text-muted-foreground">
            <Info className="size-3.5 text-primary" />
            <span>Estimated relevance rankings — not ATS scores</span>
          </div>
        </div>

        {/* Bottom Row: Live Health Telemetry */}
        {healthLoading && !health ? (
          <div
            className="optical-shimmer h-9 rounded-lg bg-surface-2"
            aria-label="Loading matching engine status"
            aria-busy="true"
          />
        ) : healthError && !health ? (
          <div
            role="status"
            className="flex items-start gap-2 rounded-lg border border-amber-500/35 bg-amber-500/10 px-3 py-2 text-xs text-amber-800 dark:text-amber-300"
          >
            <AlertTriangle className="mt-0.5 size-4 shrink-0" />
            <span>
              Could not read <code className="font-mono">/api/matching/health</code>:{" "}
              {healthError}
            </span>
          </div>
        ) : (
          <div className="flex flex-col justify-between gap-2.5 sm:flex-row sm:items-center">
            <div className="flex min-w-0 items-start gap-3 sm:items-center">
              <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg border border-border bg-surface-2 text-primary sm:mt-0">
                {isMatchingLoading &&
                effectiveSemanticState === "not_loaded" &&
                includeSemantic ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : effectiveSemanticState === "ready" && includeSemantic ? (
                  <CheckCircle2 className="size-4 text-emerald-600 dark:text-emerald-400" />
                ) : (
                  <Cpu className="size-4" />
                )}
              </span>

              <div className="min-w-0 space-y-0.5">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge
                    variant="outline"
                    className={cn(
                      "font-mono text-[10px] uppercase tracking-wider",
                      semanticMeta.toneClass
                    )}
                  >
                    {semanticMeta.label}
                  </Badge>
                  <span className="font-mono text-[11px] text-muted-foreground">
                    Keyword:{" "}
                    <strong className="font-semibold text-foreground">
                      {effectiveKeywordEngine}
                    </strong>
                  </span>
                  {health && (
                    <span className="font-mono text-[11px] text-muted-foreground">
                      · {health.scoring_version} · Taxonomy{" "}
                      {health.skill_taxonomy_version}
                    </span>
                  )}
                </div>
                <p className="text-xs text-muted-foreground">{semanticMeta.detail}</p>
              </div>
            </div>

            {weightSummary && (
              <div className="shrink-0 font-mono text-[11px] tabular-nums text-muted-foreground">
                {weightSummary}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Explicit Degraded / Semantic Unavailable Banner */}
      {showDegradedBanner && effectiveReason && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-amber-500/35 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-800 dark:text-amber-300"
        >
          <AlertTriangle className="mt-0.5 size-4 shrink-0" />
          <div>
            <span className="font-semibold">Degraded / Deterministic Mode Active: </span>
            <span>{effectiveReason}</span>
          </div>
        </div>
      )}

      {/* User-Selected Deterministic Mode Notice (separate from engine failure) */}
      {!showDegradedBanner && !includeSemantic && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-border-strong bg-surface-2/80 px-4 py-2.5 text-xs text-muted-foreground"
        >
          <Info className="mt-0.5 size-4 shrink-0 text-primary" />
          <div>
            <span className="font-semibold text-foreground">
              Deterministic Filter Active:{" "}
            </span>
            <span>
              Semantic similarity is turned off by filter (
              <code className="font-mono text-[11px] text-foreground">
                include_semantic=false
              </code>
              ). Scores use deterministic signals only with re-normalized weights.
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
