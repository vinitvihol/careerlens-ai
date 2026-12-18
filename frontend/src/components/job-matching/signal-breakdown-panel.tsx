"use client";

import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { cn } from "cn";
import type {
  MatchExplanationDetails,
  ScoreBreakdown,
  SignalContribution,
  SkillMatchSummary,
} from "@/types/matching";

interface SignalBreakdownPanelProps {
  scoreBreakdown: ScoreBreakdown;
  skills: SkillMatchSummary;
  explanationDetails: MatchExplanationDetails | null;
  semanticState: string;
  keywordEngine: string;
  degradedReason: string | null;
}

const SIGNAL_META: Record<string, { label: string; subtitle: string }> = {
  skill: {
    label: "Explicit Skill Evidence",
    subtitle: "Canonical required & preferred skill match coverage",
  },
  semantic: {
    label: "Semantic Similarity (all-MiniLM-L6-v2)",
    subtitle: "Local CPU dense vector similarity",
  },
  keyword: {
    label: "Keyword Relevance (BM25)",
    subtitle: "Lexical term relevance across indexed job text",
  },
  occupation: {
    label: "Occupation Alignment (ESCO/O*NET)",
    subtitle: "Role-family & secondary specialization compatibility",
  },
  seniority: {
    label: "Seniority Alignment",
    subtitle: "Evidence-grounded tier & career level compatibility",
  },
};

function getStatusBadgeMeta(status: string): { label: string; className: string } {
  switch (status) {
    case "active":
      return {
        label: "Active",
        className:
          "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
      };
    case "degraded":
      return {
        label: "Degraded",
        className:
          "border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300",
      };
    case "unavailable":
      return {
        label: "Unavailable",
        className:
          "border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300",
      };
    case "uncertain":
    default:
      return {
        label: "Uncertain",
        className: "border-border-strong bg-surface-2 text-muted-foreground",
      };
  }
}

function synthesizeJm1Signals({
  scoreBreakdown,
  skills,
  semanticState,
  keywordEngine,
  degradedReason,
}: Omit<SignalBreakdownPanelProps, "explanationDetails">): SignalContribution[] {
  const reqCov =
    skills.required_coverage !== null
      ? `${Math.round(skills.required_coverage * 100)}% required coverage`
      : "no explicit required skills listed";

  return [
    {
      signal: "skill",
      raw_score: scoreBreakdown.skill_score,
      effective_weight: scoreBreakdown.effective_weights.skill,
      weighted_points:
        scoreBreakdown.skill_score !== null
          ? Number(
              (
                scoreBreakdown.skill_score * scoreBreakdown.effective_weights.skill
              ).toFixed(1)
            )
          : null,
      status: scoreBreakdown.skill_score !== null ? "active" : "uncertain",
      note:
        scoreBreakdown.skill_score !== null
          ? `Canonical skill comparison (${reqCov}).`
          : "Job had no structured or extractable skill requirements; skill weight re-allocated.",
    },
    {
      signal: "semantic",
      raw_score: scoreBreakdown.semantic_score,
      effective_weight: scoreBreakdown.effective_weights.semantic,
      weighted_points:
        scoreBreakdown.semantic_score !== null
          ? Number(
              (
                scoreBreakdown.semantic_score *
                scoreBreakdown.effective_weights.semantic
              ).toFixed(1)
            )
          : null,
      status:
        scoreBreakdown.semantic_score !== null
          ? "active"
          : semanticState === "unavailable"
            ? "degraded"
            : "unavailable",
      note:
        scoreBreakdown.semantic_score !== null
          ? `State: ${semanticState} · Local CPU cosine similarity.`
          : degradedReason ??
            "Semantic similarity unavailable or skipped; weights re-normalized across active deterministic signals.",
    },
    {
      signal: "keyword",
      raw_score: scoreBreakdown.keyword_score,
      effective_weight: scoreBreakdown.effective_weights.keyword,
      weighted_points:
        scoreBreakdown.keyword_score !== null
          ? Number(
              (
                scoreBreakdown.keyword_score *
                scoreBreakdown.effective_weights.keyword
              ).toFixed(1)
            )
          : null,
      status: scoreBreakdown.keyword_score !== null ? "active" : "unavailable",
      note:
        scoreBreakdown.keyword_score !== null
          ? `Lexical BM25 overlap via ${keywordEngine}.`
          : "No lexical BM25 overlap signal available.",
    },
  ];
}

export function SignalBreakdownPanel({
  scoreBreakdown,
  skills,
  explanationDetails,
  semanticState,
  keywordEngine,
  degradedReason,
}: SignalBreakdownPanelProps) {
  const contributions =
    explanationDetails && explanationDetails.signal_contributions.length > 0
      ? explanationDetails.signal_contributions
      : synthesizeJm1Signals({
          scoreBreakdown,
          skills,
          semanticState,
          keywordEngine,
          degradedReason,
        });

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
          Signal Breakdown (Effective Weights)
        </h3>
        <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
          {scoreBreakdown.active_components.length} of {contributions.length} active
        </span>
      </div>

      <div className="space-y-2">
        {contributions.map((contrib) => {
          const meta = SIGNAL_META[contrib.signal] ?? {
            label: contrib.signal,
            subtitle: "Matching signal",
          };
          const statusMeta = getStatusBadgeMeta(contrib.status);
          const isScored = contrib.raw_score !== null;

          return (
            <div
              key={contrib.signal}
              className="space-y-2 rounded-xl border border-border bg-surface-2/65 p-3"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 space-y-0.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <p className="text-xs font-medium text-foreground">
                      {meta.label}
                    </p>
                    <Badge
                      variant="outline"
                      className={cn(
                        "px-1.5 py-0 font-mono text-[9px] uppercase tracking-wider",
                        statusMeta.className
                      )}
                    >
                      {statusMeta.label}
                    </Badge>
                  </div>
                  <p className="text-[11px] leading-snug text-muted-foreground">
                    {contrib.note || meta.subtitle}
                  </p>
                </div>

                <div className="shrink-0 text-right">
                  <p className="font-heading text-sm font-semibold tabular-nums text-foreground">
                    {isScored
                      ? `${contrib.raw_score!.toFixed(1)}%`
                      : contrib.status === "uncertain"
                        ? "Uncertain"
                        : "Unavailable"}
                  </p>
                  <p className="font-mono text-[10px] tabular-nums text-muted-foreground">
                    Weight: {(contrib.effective_weight * 100).toFixed(1)}%
                    {contrib.weighted_points !== null
                      ? ` · +${contrib.weighted_points.toFixed(1)} pts`
                      : ""}
                  </p>
                </div>
              </div>

              {isScored ? (
                <Progress
                  value={Math.max(0, Math.min(100, contrib.raw_score!))}
                  className="h-1.5"
                />
              ) : (
                <p className="font-mono text-[10px] text-amber-700 dark:text-amber-300">
                  Excluded from weighted average; remaining active signals re-normalized.
                </p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
