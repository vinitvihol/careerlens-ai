"use client";

import { useState } from "react";
import {
  ChevronDown,
  Cpu,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Sparkles,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "cn";
import type { MatchSortOption } from "@/types/matching";

export interface MatchFilterState {
  q: string;
  location: string;
  employmentType: string;
  experienceLevel: string;
  minScore: string;
  sortBy: MatchSortOption;
  includeSemantic: boolean;
  limit: number;
}

interface MatchFiltersProps {
  filters: MatchFilterState;
  activeFilterCount: number;
  disabled?: boolean;
  onChange: (next: MatchFilterState) => void;
  onReset: () => void;
}

const INPUT_CLASS =
  "h-10 w-full rounded-xl border border-border-strong/80 bg-surface-2 px-3 text-sm text-foreground placeholder:text-muted-foreground/65 transition-colors focus:border-primary focus:bg-background focus:outline-none focus:ring-2 focus:ring-primary/20";

export function MatchFilters({
  filters,
  activeFilterCount,
  disabled = false,
  onChange,
  onReset,
}: MatchFiltersProps) {
  const [advancedOpen, setAdvancedOpen] = useState(false);

  const updateField = <K extends keyof MatchFilterState>(
    key: K,
    value: MatchFilterState[K]
  ) => {
    onChange({ ...filters, [key]: value });
  };

  return (
    <section
      aria-label="Match search and filters"
      className="surface-optical rounded-2xl border border-border-strong/75 bg-card"
    >
      {/* Primary Command Search Row */}
      <div className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:p-5">
        <div className="relative min-w-0 flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <input
            type="search"
            value={filters.q}
            disabled={disabled}
            onChange={(e) => updateField("q", e.target.value)}
            placeholder="Filter matched roles by title, company, location, or skill..."
            aria-label="Filter matched jobs"
            className="h-11 w-full rounded-xl border border-border-strong/80 bg-surface-2 pl-10 pr-9 text-sm text-foreground placeholder:text-muted-foreground/65 transition-colors focus:border-primary focus:bg-background focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:opacity-60"
          />
          {filters.q && (
            <button
              type="button"
              onClick={() => updateField("q", "")}
              aria-label="Clear search query"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-muted-foreground hover:bg-surface-3 hover:text-foreground"
            >
              <X className="size-3.5" />
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Hybrid vs Deterministic Mode Toggle */}
          <button
            type="button"
            disabled={disabled}
            aria-pressed={filters.includeSemantic}
            onClick={() => updateField("includeSemantic", !filters.includeSemantic)}
            className={cn(
              "inline-flex h-11 items-center gap-2 rounded-xl border px-3.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 disabled:opacity-60",
              filters.includeSemantic
                ? "border-primary/40 bg-primary/10 text-primary"
                : "border-border-strong bg-surface-2 text-muted-foreground hover:text-foreground"
            )}
            title="Toggle between full Hybrid mode (Skill + MiniLM + BM25) and Deterministic-only mode (Skill + BM25)"
          >
            {filters.includeSemantic ? (
              <>
                <Sparkles className="size-3.5" />
                <span>Hybrid Mode</span>
              </>
            ) : (
              <>
                <Cpu className="size-3.5" />
                <span>Deterministic Only</span>
              </>
            )}
          </button>

          <Button
            type="button"
            variant="outline"
            disabled={disabled}
            aria-expanded={advancedOpen}
            onClick={() => setAdvancedOpen((prev) => !prev)}
            className="h-11 gap-2 rounded-xl border-border-strong bg-surface-2 px-3.5 text-xs font-medium hover:bg-surface-3"
          >
            <SlidersHorizontal className="size-3.5 text-primary" />
            <span>Filters</span>
            {activeFilterCount > 0 && (
              <Badge
                variant="outline"
                className="border-primary/35 bg-primary/10 px-1.5 py-0 font-mono text-[10px] text-primary"
              >
                {activeFilterCount}
              </Badge>
            )}
            <ChevronDown
              className={cn(
                "size-3.5 transition-transform duration-200",
                advancedOpen && "rotate-180"
              )}
            />
          </Button>

          {activeFilterCount > 0 && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={disabled}
              onClick={onReset}
              className="h-11 gap-1.5 px-3 text-xs text-muted-foreground hover:text-foreground"
            >
              <RotateCcw className="size-3.5" />
              Reset
            </Button>
          )}
        </div>
      </div>

      {/* Collapsible Advanced Filters Grid */}
      {advancedOpen && (
        <div className="optical-page-enter border-t border-border/80 bg-surface-2/35 p-4 sm:p-5">
          <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <div className="space-y-1.5">
              <label
                htmlFor="match-filter-location"
                className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground"
              >
                Location
              </label>
              <input
                id="match-filter-location"
                type="text"
                value={filters.location}
                disabled={disabled}
                onChange={(e) => updateField("location", e.target.value)}
                placeholder="e.g. Remote, US"
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="match-filter-employment"
                className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground"
              >
                Employment Type
              </label>
              <select
                id="match-filter-employment"
                value={filters.employmentType}
                disabled={disabled}
                onChange={(e) => updateField("employmentType", e.target.value)}
                className={INPUT_CLASS}
              >
                <option value="">All types</option>
                <option value="full_time">Full Time</option>
                <option value="part_time">Part Time</option>
                <option value="contract">Contract</option>
                <option value="freelance">Freelance</option>
                <option value="internship">Internship</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="match-filter-experience"
                className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground"
              >
                Experience Level
              </label>
              <select
                id="match-filter-experience"
                value={filters.experienceLevel}
                disabled={disabled}
                onChange={(e) => updateField("experienceLevel", e.target.value)}
                className={INPUT_CLASS}
              >
                <option value="">Any (incl. unspecified)</option>
                <option value="entry">Entry</option>
                <option value="junior">Junior</option>
                <option value="mid">Mid</option>
                <option value="senior">Senior</option>
                <option value="lead">Lead</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="match-filter-minscore"
                className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground"
              >
                Min Relevance Est.
              </label>
              <select
                id="match-filter-minscore"
                value={filters.minScore}
                disabled={disabled}
                onChange={(e) => updateField("minScore", e.target.value)}
                className={INPUT_CLASS}
              >
                <option value="">Any score</option>
                <option value="25">25%+ Relevance Est.</option>
                <option value="50">50%+ Relevance Est.</option>
                <option value="70">70%+ Relevance Est.</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="match-filter-sort"
                className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground"
              >
                Sort Results
              </label>
              <select
                id="match-filter-sort"
                value={filters.sortBy}
                disabled={disabled}
                onChange={(e) =>
                  updateField("sortBy", e.target.value as MatchSortOption)
                }
                className={INPUT_CLASS}
              >
                <option value="relevance">Relevance Estimate (Hybrid Rank)</option>
                <option value="skill_coverage">Skill Evidence Score</option>
                <option value="keyword_score">BM25 Keyword Score</option>
                <option value="posted_at">Most Recently Posted</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="match-filter-limit"
                className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground"
              >
                Page Size
              </label>
              <select
                id="match-filter-limit"
                value={String(filters.limit)}
                disabled={disabled}
                onChange={(e) =>
                  updateField("limit", Number.parseInt(e.target.value, 10) || 20)
                }
                className={INPUT_CLASS}
              >
                <option value="10">10 per page</option>
                <option value="20">20 per page</option>
                <option value="50">50 per page</option>
              </select>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
