"use client";

import { useState, type KeyboardEvent } from "react";
import {
  ArrowDownUp,
  ChevronDown,
  Loader2,
  Plus,
  RotateCcw,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "cn";
import type { JobSortField, SortOrder } from "@/types/jobs";
import { formatEnumLabel } from "./formatters";

export interface JobFilterState {
  q: string;
  title: string;
  company: string;
  location: string;
  experienceLevel: string;
  employmentType: string;
  skills: string[];
  sortBy: JobSortField;
  sortOrder: SortOrder;
  limit: number;
}

interface JobFiltersProps {
  filters: JobFilterState;
  isSearching: boolean;
  activeFilterCount: number;
  onUpdate: (patch: Partial<JobFilterState>) => void;
  onReset: () => void;
}

const EXPERIENCE_OPTIONS = [
  { value: "", label: "All experience levels" },
  { value: "entry", label: "Entry" },
  { value: "mid", label: "Mid" },
  { value: "senior", label: "Senior" },
  { value: "lead", label: "Lead" },
  { value: "executive", label: "Executive" },
];

const EMPLOYMENT_OPTIONS = [
  { value: "", label: "All employment types" },
  { value: "full_time", label: "Full Time" },
  { value: "part_time", label: "Part Time" },
  { value: "contract", label: "Contract" },
  { value: "internship", label: "Internship" },
  { value: "freelance", label: "Freelance" },
];

const SORT_OPTIONS: Array<{ value: JobSortField; label: string }> = [
  { value: "posted_at", label: "Posting date" },
  { value: "created_at", label: "Recently added" },
  { value: "title", label: "Job title" },
  { value: "company", label: "Company" },
];

const INPUT_CLASS =
  "h-9 w-full rounded-lg border border-border-strong/80 bg-background/85 px-3 text-sm text-foreground placeholder:text-muted-foreground/65 transition-colors focus:border-primary focus:bg-background focus:outline-none focus:ring-2 focus:ring-primary/20";

export function JobFilters({
  filters,
  isSearching,
  activeFilterCount,
  onUpdate,
  onReset,
}: JobFiltersProps) {
  const [skillInput, setSkillInput] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(false);

  const addSkill = (raw: string) => {
    const parts = raw
      .split(",")
      .map((part) => part.trim())
      .filter((part) => part.length > 0);
    if (parts.length === 0) return;

    const existingLower = new Set(filters.skills.map((s) => s.toLowerCase()));
    const nextSkills = [...filters.skills];
    for (const part of parts) {
      if (!existingLower.has(part.toLowerCase())) {
        existingLower.add(part.toLowerCase());
        nextSkills.push(part);
      }
    }
    onUpdate({ skills: nextSkills });
    setSkillInput("");
  };

  const handleSkillKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      addSkill(skillInput);
    }
  };

  const removeSkill = (target: string) => {
    onUpdate({
      skills: filters.skills.filter((s) => s.toLowerCase() !== target.toLowerCase()),
    });
  };

  const activeChips: Array<{ key: string; label: string; onRemove: () => void }> = [];
  if (filters.q.trim()) {
    activeChips.push({
      key: "q",
      label: `Keyword: ${filters.q.trim()}`,
      onRemove: () => onUpdate({ q: "" }),
    });
  }
  if (filters.title.trim()) {
    activeChips.push({
      key: "title",
      label: `Title: ${filters.title.trim()}`,
      onRemove: () => onUpdate({ title: "" }),
    });
  }
  if (filters.company.trim()) {
    activeChips.push({
      key: "company",
      label: `Company: ${filters.company.trim()}`,
      onRemove: () => onUpdate({ company: "" }),
    });
  }
  if (filters.location.trim()) {
    activeChips.push({
      key: "location",
      label: `Location: ${filters.location.trim()}`,
      onRemove: () => onUpdate({ location: "" }),
    });
  }
  if (filters.experienceLevel.trim()) {
    activeChips.push({
      key: "experience",
      label: `Experience: ${formatEnumLabel(filters.experienceLevel) ?? filters.experienceLevel}`,
      onRemove: () => onUpdate({ experienceLevel: "" }),
    });
  }
  if (filters.employmentType.trim()) {
    activeChips.push({
      key: "employment",
      label: `Type: ${formatEnumLabel(filters.employmentType) ?? filters.employmentType}`,
      onRemove: () => onUpdate({ employmentType: "" }),
    });
  }
  for (const skill of filters.skills) {
    activeChips.push({
      key: `skill-${skill}`,
      label: `Skill: ${skill}`,
      onRemove: () => removeSkill(skill),
    });
  }

  return (
    <section
      aria-label="Job search and filter controls"
      className="surface-optical overflow-hidden rounded-2xl border border-border-strong/80 bg-card"
    >
      {/* Hero Command Search Bar */}
      <div className="flex flex-col gap-3 p-3 sm:p-4 lg:flex-row lg:items-center lg:gap-4">
        <div className="relative flex flex-1 items-center rounded-xl border border-border-strong/75 bg-surface-2/85 transition-colors focus-within:border-primary/70 focus-within:bg-background focus-within:ring-2 focus-within:ring-primary/20">
          <Search
            className="pointer-events-none ml-3.5 size-4 shrink-0 text-primary"
            aria-hidden="true"
          />
          <input
            type="search"
            value={filters.q}
            onChange={(e) => onUpdate({ q: e.target.value })}
            placeholder="Search roles, companies, stack, or keywords across PostgreSQL..."
            aria-label="Keyword search"
            className="h-11 w-full bg-transparent px-3 text-sm text-foreground placeholder:text-muted-foreground/65 focus:outline-none sm:h-12"
          />
          <div className="mr-2.5 flex items-center gap-1.5">
            {isSearching && (
              <Loader2
                className="size-3.5 animate-spin text-[var(--brand-cyan)]"
                aria-label="Searching jobs"
              />
            )}
            {filters.q.length > 0 && (
              <button
                type="button"
                onClick={() => onUpdate({ q: "" })}
                aria-label="Clear keyword search"
                className="rounded-md p-1 text-muted-foreground transition-colors hover:bg-surface-3 hover:text-foreground"
              >
                <X className="size-3.5" />
              </button>
            )}
          </div>
        </div>

        {/* Right Command Controls */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 rounded-lg border border-border-strong/75 bg-surface-2 px-2.5">
            <label
              htmlFor="jobs-sort-by"
              className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground"
            >
              Sort
            </label>
            <select
              id="jobs-sort-by"
              value={filters.sortBy}
              onChange={(e) => onUpdate({ sortBy: e.target.value as JobSortField })}
              className="h-9 bg-transparent pr-1 text-xs font-medium text-foreground focus:outline-none"
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value} className="bg-card text-foreground">
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() =>
              onUpdate({ sortOrder: filters.sortOrder === "desc" ? "asc" : "desc" })
            }
            aria-label={`Sort order ${filters.sortOrder === "desc" ? "descending" : "ascending"}`}
            className="h-9 gap-1.5 border-border-strong/75 bg-surface-2 px-3 font-mono text-xs hover:bg-surface-3"
          >
            <ArrowDownUp className="size-3.5 text-primary" />
            {filters.sortOrder === "desc" ? "Desc" : "Asc"}
          </Button>

          <select
            aria-label="Results per page"
            value={filters.limit}
            onChange={(e) => onUpdate({ limit: Number(e.target.value) })}
            className="h-9 rounded-lg border border-border-strong/75 bg-surface-2 px-2.5 font-mono text-xs font-medium text-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
          >
            <option value={10} className="bg-card text-foreground">10 / page</option>
            <option value={20} className="bg-card text-foreground">20 / page</option>
            <option value={50} className="bg-card text-foreground">50 / page</option>
          </select>

          <Button
            type="button"
            variant={showAdvanced ? "default" : "outline"}
            size="sm"
            aria-expanded={showAdvanced}
            onClick={() => setShowAdvanced((prev) => !prev)}
            className={cn(
              "h-9 gap-1.5 px-3 text-xs",
              !showAdvanced && "border-border-strong/75 bg-surface-2 hover:bg-surface-3"
            )}
          >
            <SlidersHorizontal className="size-3.5" />
            <span>Filters</span>
            {activeFilterCount > 0 && (
              <span
                className={cn(
                  "rounded-full px-1.5 py-0.5 font-mono text-[10px] font-semibold leading-none",
                  showAdvanced
                    ? "bg-primary-foreground/20 text-primary-foreground"
                    : "bg-primary text-primary-foreground"
                )}
              >
                {activeFilterCount}
              </span>
            )}
            <ChevronDown
              className={cn(
                "size-3.5 transition-transform duration-200",
                showAdvanced && "rotate-180"
              )}
            />
          </Button>
        </div>
      </div>

      {/* Active Filter Summary Ribbon */}
      {activeChips.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/75 bg-surface-2/40 px-4 py-2.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
              Active
            </span>
            {activeChips.map((chip) => (
              <Badge
                key={chip.key}
                variant="outline"
                className="h-6 gap-1 border-primary/35 bg-primary/10 px-2 text-xs text-primary"
              >
                <span>{chip.label}</span>
                <button
                  type="button"
                  onClick={chip.onRemove}
                  aria-label={`Remove ${chip.label}`}
                  className="rounded-full p-0.5 transition-colors hover:bg-primary/20"
                >
                  <X className="size-3" />
                </button>
              </Badge>
            ))}
          </div>

          <Button
            type="button"
            variant="ghost"
            size="xs"
            onClick={onReset}
            className="gap-1 text-xs text-muted-foreground hover:text-foreground"
          >
            <RotateCcw className="size-3" />
            Reset all
          </Button>
        </div>
      )}

      {/* Collapsible Structured Filter Drawer */}
      {showAdvanced && (
        <div className="optical-page-enter space-y-4 border-t border-border/80 bg-surface-2/50 p-4 sm:p-5">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            <div className="space-y-1.5">
              <label
                htmlFor="filter-title"
                className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground"
              >
                Job title
              </label>
              <input
                id="filter-title"
                type="text"
                value={filters.title}
                onChange={(e) => onUpdate({ title: e.target.value })}
                placeholder="e.g. Backend Engineer"
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="filter-company"
                className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground"
              >
                Company
              </label>
              <input
                id="filter-company"
                type="text"
                value={filters.company}
                onChange={(e) => onUpdate({ company: e.target.value })}
                placeholder="e.g. Unio Digital"
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="filter-location"
                className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground"
              >
                Location
              </label>
              <input
                id="filter-location"
                type="text"
                value={filters.location}
                onChange={(e) => onUpdate({ location: e.target.value })}
                placeholder="e.g. Worldwide, USA"
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="filter-experience"
                className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground"
              >
                Experience level
              </label>
              <select
                id="filter-experience"
                value={filters.experienceLevel}
                onChange={(e) => onUpdate({ experienceLevel: e.target.value })}
                className={INPUT_CLASS}
              >
                {EXPERIENCE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value} className="bg-card text-foreground">
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="filter-employment"
                className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground"
              >
                Employment type
              </label>
              <select
                id="filter-employment"
                value={filters.employmentType}
                onChange={(e) => onUpdate({ employmentType: e.target.value })}
                className={INPUT_CLASS}
              >
                {EMPLOYMENT_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value} className="bg-card text-foreground">
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="filter-skill-input"
                className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground"
              >
                Required skill filter
              </label>
              <div className="flex items-center gap-1.5">
                <input
                  id="filter-skill-input"
                  type="text"
                  value={skillInput}
                  onChange={(e) => setSkillInput(e.target.value)}
                  onKeyDown={handleSkillKeyDown}
                  placeholder="Type skill + Enter"
                  aria-label="Add skill filter"
                  className={INPUT_CLASS}
                />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => addSkill(skillInput)}
                  disabled={!skillInput.trim()}
                  className="h-9 shrink-0 border-border-strong bg-background px-2.5 text-xs"
                >
                  <Plus className="size-3.5" />
                  Add
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
