"use client";

import { useState, type KeyboardEvent } from "react";
import {
  ArrowDownUp,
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
  "h-9 w-full rounded-lg border border-border bg-background px-3 text-sm text-foreground placeholder:text-muted-foreground/70 focus:border-primary/60 focus:outline-none focus:ring-2 focus:ring-primary/20";

export function JobFilters({
  filters,
  isSearching,
  activeFilterCount,
  onUpdate,
  onReset,
}: JobFiltersProps) {
  const [skillInput, setSkillInput] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(true);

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

  return (
    <div className="space-y-4 rounded-xl border border-border bg-card p-4 sm:p-5">
      {/* Primary search & sort bar */}
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
        <div className="relative flex-1">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <input
            type="search"
            value={filters.q}
            onChange={(e) => onUpdate({ q: e.target.value })}
            placeholder="Search keyword across title, company, description, or skills..."
            aria-label="Keyword search"
            className={cn(INPUT_CLASS, "h-10 pl-9 pr-16")}
          />
          <div className="absolute right-2.5 top-1/2 flex -translate-y-1/2 items-center gap-1.5">
            {isSearching && (
              <Loader2
                className="size-3.5 animate-spin text-primary"
                aria-label="Searching jobs"
              />
            )}
            {filters.q.length > 0 && (
              <button
                type="button"
                onClick={() => onUpdate({ q: "" })}
                aria-label="Clear keyword search"
                className="rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <X className="size-3.5" />
              </button>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5">
            <label htmlFor="jobs-sort-by" className="text-xs text-muted-foreground">
              Sort
            </label>
            <select
              id="jobs-sort-by"
              value={filters.sortBy}
              onChange={(e) => onUpdate({ sortBy: e.target.value as JobSortField })}
              className="h-10 rounded-lg border border-border bg-background px-2.5 text-xs font-medium text-foreground focus:border-primary/60 focus:outline-none focus:ring-2 focus:ring-primary/20"
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <Button
            type="button"
            variant="outline"
            size="lg"
            onClick={() =>
              onUpdate({ sortOrder: filters.sortOrder === "desc" ? "asc" : "desc" })
            }
            aria-label={`Sort order ${filters.sortOrder === "desc" ? "descending" : "ascending"}`}
            className="h-10 gap-1.5 px-3 text-xs"
          >
            <ArrowDownUp className="size-3.5 text-primary" />
            {filters.sortOrder === "desc" ? "Desc" : "Asc"}
          </Button>

          <select
            aria-label="Results per page"
            value={filters.limit}
            onChange={(e) => onUpdate({ limit: Number(e.target.value) })}
            className="h-10 rounded-lg border border-border bg-background px-2.5 text-xs font-medium text-foreground focus:border-primary/60 focus:outline-none focus:ring-2 focus:ring-primary/20"
          >
            <option value={10}>10 / page</option>
            <option value={20}>20 / page</option>
            <option value={50}>50 / page</option>
          </select>

          <Button
            type="button"
            variant={showAdvanced ? "secondary" : "outline"}
            size="lg"
            onClick={() => setShowAdvanced((prev) => !prev)}
            className="h-10 gap-1.5 px-3 text-xs"
          >
            <SlidersHorizontal className="size-3.5" />
            Filters
            {activeFilterCount > 0 && (
              <span className="ml-0.5 rounded-full bg-primary px-1.5 py-0.2 text-[10px] font-semibold text-primary-foreground">
                {activeFilterCount}
              </span>
            )}
          </Button>
        </div>
      </div>

      {/* Structured filters */}
      {showAdvanced && (
        <div className="space-y-3 border-t border-border/80 pt-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            <div className="space-y-1">
              <label htmlFor="filter-title" className="text-xs font-medium text-muted-foreground">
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

            <div className="space-y-1">
              <label htmlFor="filter-company" className="text-xs font-medium text-muted-foreground">
                Company
              </label>
              <input
                id="filter-company"
                type="text"
                value={filters.company}
                onChange={(e) => onUpdate({ company: e.target.value })}
                placeholder="e.g. Northstar"
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="filter-location" className="text-xs font-medium text-muted-foreground">
                Location
              </label>
              <input
                id="filter-location"
                type="text"
                value={filters.location}
                onChange={(e) => onUpdate({ location: e.target.value })}
                placeholder="e.g. Remote, London"
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1">
              <label
                htmlFor="filter-experience"
                className="text-xs font-medium text-muted-foreground"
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
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1">
              <label
                htmlFor="filter-employment"
                className="text-xs font-medium text-muted-foreground"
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
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Skills filter + Reset */}
          <div className="flex flex-col gap-2.5 pt-1 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-1 flex-wrap items-center gap-2">
              <div className="flex w-full max-w-xs items-center gap-1.5">
                <input
                  type="text"
                  value={skillInput}
                  onChange={(e) => setSkillInput(e.target.value)}
                  onKeyDown={handleSkillKeyDown}
                  placeholder="Filter by skill (e.g. Python) + Enter"
                  aria-label="Add skill filter"
                  className={cn(INPUT_CLASS, "h-8 text-xs")}
                />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => addSkill(skillInput)}
                  disabled={!skillInput.trim()}
                  className="h-8 px-2.5 text-xs"
                >
                  <Plus className="size-3.5" />
                  Add
                </Button>
              </div>

              {filters.skills.map((skill) => (
                <Badge
                  key={skill}
                  variant="outline"
                  className="h-6 gap-1 border-primary/35 bg-primary/10 px-2 text-xs text-primary"
                >
                  <span>{skill}</span>
                  <button
                    type="button"
                    onClick={() => removeSkill(skill)}
                    aria-label={`Remove ${skill} filter`}
                    className="rounded-full p-0.5 hover:bg-primary/20"
                  >
                    <X className="size-3" />
                  </button>
                </Badge>
              ))}
            </div>

            {activeFilterCount > 0 && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={onReset}
                className="w-fit gap-1.5 text-xs text-muted-foreground hover:text-foreground"
              >
                <RotateCcw className="size-3" />
                Reset all filters
              </Button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
