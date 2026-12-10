"use client";

import { useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Briefcase,
  CheckCircle2,
  MapPin,
  Sparkles,
} from "lucide-react";

import { OpticalRingMeter, Reveal } from "@/components/motion";
import { cn } from "cn";

type TabId = "resume" | "jobs" | "matching" | "gaps";

interface ShowcaseTab {
  id: TabId;
  label: string;
  shortLabel: string;
  status: "Live Module" | "Planned";
}

const TABS: ShowcaseTab[] = [
  {
    id: "resume",
    label: "Resume Analyzer",
    shortLabel: "Resume",
    status: "Live Module",
  },
  {
    id: "jobs",
    label: "Job Discovery",
    shortLabel: "Jobs",
    status: "Live Module",
  },
  {
    id: "matching",
    label: "Job Matching",
    shortLabel: "Matching",
    status: "Planned",
  },
  {
    id: "gaps",
    label: "Skill Gaps",
    shortLabel: "Gaps",
    status: "Planned",
  },
];

const SAMPLE_PIPELINE = [
  { step: "01", title: "PDF Upload", state: "Sample binary · Verified" },
  { step: "02", title: "PyMuPDF Extraction", state: "2 pages extracted · Demo" },
  { step: "03", title: "Field Mapping", state: "8/9 structured fields · Demo" },
];

const SAMPLE_DETECTED_FIELDS = [
  { label: "Full Name", present: true },
  { label: "Email Address", present: true },
  { label: "Phone Number", present: true },
  { label: "Summary", present: true },
  { label: "Work Experience", present: true },
  { label: "Education", present: true },
  { label: "Projects", present: true },
  { label: "Skills", present: true },
  { label: "Certifications", present: false },
];

const SAMPLE_JOBS = [
  {
    initials: "NS",
    title: "Backend Python Engineer",
    company: "Northstar Systems (Sample)",
    location: "Remote",
    type: "Full Time",
    skills: ["Python", "FastAPI", "PostgreSQL", "Docker"],
  },
  {
    initials: "VX",
    title: "Full-Stack TypeScript Engineer",
    company: "Vector Grid Labs (Sample)",
    location: "Hybrid · Berlin",
    type: "Full Time",
    skills: ["TypeScript", "React", "Next.js", "SQL"],
  },
  {
    initials: "AL",
    title: "Applied ML Platform Engineer",
    company: "Aperture Cloud (Sample)",
    location: "Remote",
    type: "Contract",
    skills: ["Python", "Scikit-learn", "FastAPI", "Linux"],
  },
];

const SAMPLE_MATCH_ROWS = [
  {
    role: "Backend Python Engineer (Sample)",
    company: "Northstar Systems",
    fit: 88,
    matched: ["Python", "FastAPI", "PostgreSQL"],
    missing: ["Kubernetes"],
  },
  {
    role: "Full-Stack TypeScript Engineer (Sample)",
    company: "Vector Grid Labs",
    fit: 81,
    matched: ["TypeScript", "React", "Next.js"],
    missing: ["GraphQL"],
  },
];

const SAMPLE_GAPS = [
  {
    skill: "Kubernetes Deployment",
    priority: "High",
    evidence: "Docker Compose & Linux workflows present",
    action: "Deploy FastAPI service with health probes & Secrets",
  },
  {
    skill: "Async SQLAlchemy Tuning",
    priority: "Medium",
    evidence: "Relational modeling & query filtering present",
    action: "Benchmark GIN indexes across JSONB skill queries",
  },
];

function ResumeAnalyzerPreview() {
  return (
    <div className="space-y-5">
      <div className="grid gap-6 lg:grid-cols-[1.2fr_260px]">
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded border border-emerald-500/35 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
              Live Module Design · Sample Data
            </span>
            <span className="font-mono text-[11px] text-muted-foreground">
              sample_ml_resume.pdf · 2 pages
            </span>
          </div>

          <div>
            <h3 className="font-heading text-lg font-semibold text-foreground">
              Jordan Patel <span className="font-normal text-muted-foreground">(Sample Candidate)</span>
            </h3>
            <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
              Structured candidate identity, itemized skills, and deterministic PyMuPDF
              coverage extracted without fabricated AI scores.
            </p>
          </div>

          <div className="grid gap-2 sm:grid-cols-3">
            {SAMPLE_PIPELINE.map((item) => (
              <div
                key={item.step}
                className="rounded-lg border border-border bg-surface-2 p-3"
              >
                <p className="font-mono text-[10px] font-semibold text-primary">
                  STAGE {item.step}
                </p>
                <p className="mt-1 text-xs font-semibold text-foreground">
                  {item.title}
                </p>
                <p className="mt-0.5 text-[11px] text-muted-foreground">
                  {item.state}
                </p>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap gap-1.5 pt-1">
            {SAMPLE_DETECTED_FIELDS.map((field) => (
              <span
                key={field.label}
                className={cn(
                  "inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px]",
                  field.present
                    ? "border-primary/30 bg-primary/[0.08] text-foreground"
                    : "border-border bg-surface-2 text-muted-foreground"
                )}
              >
                <CheckCircle2
                  className={cn(
                    "size-3",
                    field.present
                      ? "text-[var(--brand-cyan)]"
                      : "text-muted-foreground/40"
                  )}
                />
                {field.label}
              </span>
            ))}
          </div>
        </div>

        <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-surface-2/75 p-5 text-center">
          <OpticalRingMeter
            value={89}
            size={112}
            strokeWidth={7}
            sublabel="8/9 fields"
            ariaLabel="Illustrative parser extraction coverage preview"
          />
          <p className="mt-3 text-xs font-semibold text-foreground">
            Parser Coverage (Sample)
          </p>
          <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
            Reflects detected fields only — never an AI or ATS rank.
          </p>
        </div>
      </div>

      <p className="border-t border-border pt-3 text-xs text-muted-foreground">
        Illustrative Resume Analyzer preview · Upload your own PDF inside Workspace for live PyMuPDF parsing.
      </p>
    </div>
  );
}

function JobDiscoveryPreview() {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="rounded border border-primary/35 bg-primary/10 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-primary">
          Live Module Design · Sample Catalog Preview
        </span>
        <span className="font-mono text-[11px] text-muted-foreground">
          GET /api/jobs · PostgreSQL indexed
        </span>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
        <div className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-surface-2/60">
          {SAMPLE_JOBS.map((job, idx) => (
            <div
              key={job.title}
              className={cn(
                "flex items-start gap-3 p-3.5",
                idx === 0 && "border-l-2 border-l-primary bg-primary/[0.06]"
              )}
            >
              <div className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-border-strong bg-card font-heading text-xs font-semibold text-primary">
                {job.initials}
              </div>
              <div className="min-w-0 flex-1 space-y-1">
                <p className="truncate font-heading text-sm font-semibold text-foreground">
                  {job.title}
                </p>
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                  <span>{job.company}</span>
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="size-3 text-[var(--brand-cyan)]" />
                    {job.location}
                  </span>
                </div>
                <div className="flex flex-wrap gap-1 pt-0.5">
                  {job.skills.map((s) => (
                    <span
                      key={s}
                      className="rounded border border-border bg-card px-1.5 py-0.5 text-[10px] font-medium text-foreground/85"
                    >
                      {s}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>

        <div className="space-y-3 rounded-xl border border-border bg-surface-2/75 p-4">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-primary">
              Role Dossier Preview
            </span>
            <span className="font-mono text-[10px] text-muted-foreground">
              Sample Entry
            </span>
          </div>
          <h4 className="font-heading text-base font-semibold text-foreground">
            Backend Python Engineer
          </h4>
          <p className="text-xs leading-relaxed text-muted-foreground">
            Clicking any row fetches live role metadata, formatted description blocks,
            and interactive click-to-filter skill badges from PostgreSQL.
          </p>
          <div className="grid grid-cols-2 gap-2 pt-1 text-[11px]">
            <div className="rounded-lg border border-border bg-card p-2.5">
              <span className="font-mono text-[9px] uppercase text-muted-foreground">
                Employment
              </span>
              <p className="mt-0.5 font-medium text-foreground">Full Time</p>
            </div>
            <div className="rounded-lg border border-border bg-card p-2.5">
              <span className="font-mono text-[9px] uppercase text-muted-foreground">
                Location
              </span>
              <p className="mt-0.5 font-medium text-foreground">Remote</p>
            </div>
          </div>
        </div>
      </div>

      <p className="border-t border-border pt-3 text-xs text-muted-foreground">
        Illustrative Job Discovery preview · Real Remotive listings live in PostgreSQL inside Workspace.
      </p>
    </div>
  );
}

function PlannedMatchingPreview() {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="rounded border border-border-strong bg-surface-2 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
          Planned Milestone · Concept Preview Only
        </span>
        <span className="inline-flex items-center gap-1 font-mono text-[11px] text-muted-foreground">
          <Sparkles className="size-3 text-[var(--brand-violet)]" />
          Not yet implemented
        </span>
      </div>

      <div className="space-y-3">
        {SAMPLE_MATCH_ROWS.map((row) => (
          <div
            key={row.role}
            className="grid gap-3 rounded-xl border border-border bg-surface-2/70 p-4 md:grid-cols-[1.3fr_1fr_auto] md:items-center"
          >
            <div>
              <p className="font-heading text-sm font-semibold text-foreground">
                {row.role}
              </p>
              <p className="text-xs text-muted-foreground">{row.company}</p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {row.matched.map((m) => (
                <span
                  key={m}
                  className="rounded border border-primary/30 bg-primary/10 px-2 py-0.5 text-[11px] text-foreground"
                >
                  ✓ {m}
                </span>
              ))}
              {row.missing.map((gap) => (
                <span
                  key={gap}
                  className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-700 dark:text-amber-300"
                >
                  Gap: {gap}
                </span>
              ))}
            </div>
            <div className="text-left md:text-right">
              <p className="font-mono text-lg font-semibold text-primary">
                {row.fit}%
              </p>
              <p className="font-mono text-[10px] text-muted-foreground">
                SAMPLE FIT
              </p>
            </div>
          </div>
        ))}
      </div>

      <p className="border-t border-border pt-3 text-xs text-muted-foreground">
        Planned Milestone Preview: Illustrative compatibility data — TF-IDF &amp; semantic scoring will arrive in a future ML milestone.
      </p>
    </div>
  );
}

function PlannedGapsPreview() {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="rounded border border-border-strong bg-surface-2 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
          Planned Milestone · Concept Preview Only
        </span>
        <span className="font-mono text-[11px] text-muted-foreground">
          Not yet implemented
        </span>
      </div>

      <div className="space-y-3">
        {SAMPLE_GAPS.map((gap) => (
          <div
            key={gap.skill}
            className="grid gap-3 rounded-xl border border-border bg-surface-2/70 p-4 md:grid-cols-[1.1fr_1fr_1.1fr]"
          >
            <div className="space-y-1">
              <p className="inline-flex items-center gap-1.5 text-sm font-semibold text-foreground">
                <AlertCircle className="size-3.5 text-amber-500" />
                {gap.skill}
              </p>
              <span className="inline-block rounded border border-border-strong bg-card px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
                {gap.priority} priority · Sample
              </span>
            </div>
            <div>
              <p className="font-mono text-[10px] uppercase text-muted-foreground">
                Current Evidence (Demo)
              </p>
              <p className="mt-0.5 text-xs text-foreground/90">{gap.evidence}</p>
            </div>
            <div>
              <p className="font-mono text-[10px] uppercase text-primary">
                Recommended Action (Demo)
              </p>
              <p className="mt-0.5 inline-flex items-start gap-1.5 text-xs text-foreground">
                <BookOpen className="mt-0.5 size-3.5 shrink-0 text-primary" />
                {gap.action}
              </p>
            </div>
          </div>
        ))}
      </div>

      <p className="border-t border-border pt-3 text-xs text-muted-foreground">
        Planned Milestone Preview: Illustrative gap roadmap — not derived from a live user profile.
      </p>
    </div>
  );
}

export function ProductShowcase() {
  const [activeTab, setActiveTab] = useState<TabId>("resume");

  return (
    <section
      id="product-demo"
      className="relative border-t border-border bg-background py-20 sm:py-28"
      aria-label="Interactive product demonstration"
    >
      <div className="editorial-grid pointer-events-none absolute inset-0 opacity-60" />

      <div className="relative mx-auto max-w-6xl px-5 sm:px-6">
        <Reveal className="mb-12">
          <p className="text-label mb-3.5 text-primary">Product Showcase</p>
          <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <h2 className="text-display-sm text-foreground">
              See what CareerLens
              <br />
              <span className="text-primary">actually builds.</span>
            </h2>
            <p className="max-w-xs text-sm leading-relaxed text-muted-foreground">
              Interactive previews below use clearly labelled sample fixtures. Live
              PostgreSQL &amp; PyMuPDF modules run inside the workspace.
            </p>
          </div>
        </Reveal>

        <Reveal delayMs={80}>
          <div className="surface-optical overflow-hidden rounded-2xl border border-border-strong bg-card shadow-xl shadow-black/10 dark:shadow-black/60">
            {/* Browser chrome strip */}
            <div className="flex items-center gap-2 border-b border-border bg-surface-2 px-4 py-3">
              <span className="size-2.5 rounded-full bg-border-strong" />
              <span className="size-2.5 rounded-full bg-border-strong" />
              <span className="size-2.5 rounded-full bg-border-strong" />
              <div className="ml-3 flex h-6 flex-1 items-center rounded border border-border bg-background px-3">
                <span className="truncate font-mono text-[11px] text-muted-foreground">
                  careerlens.ai / preview / {activeTab}
                </span>
              </div>
              <span className="ml-auto shrink-0 rounded border border-primary/35 bg-primary/10 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-primary">
                Illustrative Sample Data
              </span>
            </div>

            {/* Interactive tabs */}
            <div
              role="tablist"
              aria-label="Product showcase modules"
              className="flex overflow-x-auto border-b border-border bg-surface-2/60"
            >
              {TABS.map((tab) => {
                const isActive = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    onClick={() => setActiveTab(tab.id)}
                    className={cn(
                      "relative flex shrink-0 items-center gap-2 px-5 py-3.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary/60",
                      isActive
                        ? "text-foreground"
                        : "text-muted-foreground hover:text-foreground"
                    )}
                  >
                    {isActive && (
                      <span
                        aria-hidden="true"
                        className="absolute inset-x-0 bottom-0 h-[2px] bg-primary"
                      />
                    )}
                    <span className="sm:hidden">{tab.shortLabel}</span>
                    <span className="hidden sm:inline">{tab.label}</span>
                    <span
                      className={cn(
                        "rounded border px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-wider",
                        tab.status === "Live Module"
                          ? "border-primary/30 bg-primary/10 text-primary"
                          : "border-border-strong bg-surface-2 text-muted-foreground"
                      )}
                    >
                      {tab.status === "Live Module" ? "Live" : "Planned"}
                    </span>
                  </button>
                );
              })}
            </div>

            {/* Transitioning Panel */}
            <div key={activeTab} className="optical-page-enter p-5 sm:p-8">
              {activeTab === "resume" && <ResumeAnalyzerPreview />}
              {activeTab === "jobs" && <JobDiscoveryPreview />}
              {activeTab === "matching" && <PlannedMatchingPreview />}
              {activeTab === "gaps" && <PlannedGapsPreview />}
            </div>

            {/* Showcase footer */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border bg-surface-2 px-5 py-3.5 sm:px-6">
              <p className="inline-flex items-center gap-2 text-xs text-muted-foreground">
                <Briefcase className="size-3.5 text-primary" />
                Illustrative sample preview only — never mixed with live user analytics.
              </p>
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-primary transition-colors hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
              >
                Open live workspace
                <ArrowRight className="size-3.5" />
              </Link>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
