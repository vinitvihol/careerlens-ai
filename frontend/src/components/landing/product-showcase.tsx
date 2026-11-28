"use client";

import { useState } from "react";
import {
  CheckCircle2,
  AlertCircle,
  TrendingUp,
  BookOpen,
  Code2,
  Database,
  Layers,
  Wrench,
  ArrowRight,
  ChevronRight,
} from "lucide-react";
import { cn } from "@/lib/utils";

// ─── Types ───────────────────────────────────────────────────────────────────

type TabId = "resume" | "skills" | "jobs" | "gaps";

interface Tab {
  id: TabId;
  label: string;
  shortLabel: string;
}

// ─── Static sample data (all clearly labelled) ───────────────────────────────

const TABS: Tab[] = [
  { id: "resume", label: "Resume Intelligence", shortLabel: "Resume" },
  { id: "skills", label: "Extracted Skills", shortLabel: "Skills" },
  { id: "jobs", label: "Job Compatibility", shortLabel: "Jobs" },
  { id: "gaps", label: "Skill Gap Analysis", shortLabel: "Gaps" },
];

const RESUME_METRICS = [
  {
    label: "Overall Resume Score",
    value: 84,
    max: 100,
    color: "#3b82f6",
    detail: "Above average — strong structure and keyword density",
  },
  {
    label: "ATS Readability",
    value: 91,
    max: 100,
    color: "#22d3ee",
    detail: "Excellent — standard headings, clean formatting",
  },
  {
    label: "Technical Skills Alignment",
    value: 78,
    max: 100,
    color: "#3b82f6",
    detail: "Good — 14 of 18 target keywords present",
  },
  {
    label: "Impact & Measurable Outcomes",
    value: 62,
    max: 100,
    color: "#8b5cf6",
    detail: "Moderate — add quantified achievements to 3 roles",
  },
  {
    label: "Section Completeness",
    value: 95,
    max: 100,
    color: "#22d3ee",
    detail: "All required sections present",
  },
];

const RESUME_SIGNALS = [
  { label: "Contact information", ok: true },
  { label: "Professional summary", ok: true },
  { label: "Quantified achievements", ok: false },
  { label: "Technical skills section", ok: true },
  { label: "Education with dates", ok: true },
  { label: "GitHub / portfolio links", ok: false },
];

const SKILL_CATEGORIES = [
  {
    id: "prog",
    icon: Code2,
    label: "Programming Languages",
    color: "#3b82f6",
    skills: [
      { name: "Python", level: 92 },
      { name: "TypeScript", level: 85 },
      { name: "JavaScript", level: 88 },
      { name: "SQL", level: 74 },
    ],
  },
  {
    id: "fw",
    icon: Layers,
    label: "Frameworks & Libraries",
    color: "#22d3ee",
    skills: [
      { name: "FastAPI", level: 88 },
      { name: "React", level: 82 },
      { name: "Next.js", level: 79 },
      { name: "Scikit-learn", level: 71 },
    ],
  },
  {
    id: "db",
    icon: Database,
    label: "Databases & Storage",
    color: "#8b5cf6",
    skills: [
      { name: "PostgreSQL", level: 76 },
      { name: "Redis", level: 58 },
      { name: "MongoDB", level: 55 },
    ],
  },
  {
    id: "tools",
    icon: Wrench,
    label: "Tools & Platforms",
    color: "#3b82f6",
    skills: [
      { name: "Docker", level: 70 },
      { name: "Git", level: 91 },
      { name: "AWS (S3, EC2)", level: 62 },
      { name: "Linux / Bash", level: 78 },
    ],
  },
];

const JOBS = [
  {
    title: "Machine Learning Engineer",
    company: "Northstar Labs",
    location: "Remote · Full-time",
    score: 91,
    matched: ["Python", "Scikit-learn", "FastAPI", "PostgreSQL", "Git"],
    missing: ["PyTorch", "Kubernetes"],
    scoreColor: "#3b82f6",
    tier: "Strong match",
  },
  {
    title: "Full-Stack Developer",
    company: "Meridian Systems",
    location: "London · Hybrid",
    score: 76,
    matched: ["TypeScript", "React", "Next.js", "PostgreSQL", "Docker"],
    missing: ["GraphQL", "Terraform"],
    scoreColor: "#22d3ee",
    tier: "Good match",
  },
  {
    title: "Backend Software Engineer",
    company: "Axiom Cloud",
    location: "Remote · Contract",
    score: 68,
    matched: ["Python", "FastAPI", "SQL", "Docker", "Linux"],
    missing: ["Go", "gRPC", "Kafka"],
    scoreColor: "#8b5cf6",
    tier: "Partial match",
  },
];

const GAP_ITEMS = [
  {
    skill: "PyTorch / Deep Learning",
    priority: "High",
    priorityColor: "#ef4444",
    target: "Required in 8 of 12 ML Engineer roles",
    evidence: "Only Scikit-learn detected on resume",
    action: "Complete fast.ai Practical Deep Learning (Part 1)",
    effort: "~40 hrs",
  },
  {
    skill: "Kubernetes",
    priority: "High",
    priorityColor: "#ef4444",
    target: "Listed in 6 of 10 senior backend roles",
    evidence: "Docker present but no container orchestration",
    action: "CKA certification or hands-on k3s cluster project",
    effort: "~60 hrs",
  },
  {
    skill: "GraphQL",
    priority: "Medium",
    priorityColor: "#f59e0b",
    target: "Listed in 5 of 10 full-stack roles",
    evidence: "REST API experience only (FastAPI, Next.js routes)",
    action: "Build a small GraphQL API with Apollo Server",
    effort: "~15 hrs",
  },
  {
    skill: "System Design",
    priority: "Medium",
    priorityColor: "#f59e0b",
    target: "Assessed in senior engineering interviews",
    evidence: "No architecture diagrams or design docs on resume",
    action: "Add a system-design section to portfolio + practice interviews",
    effort: "~20 hrs",
  },
  {
    skill: "Terraform / IaC",
    priority: "Low",
    priorityColor: "#22d3ee",
    target: "Requested in 3 of 10 DevOps-adjacent roles",
    evidence: "AWS basics present; no IaC tooling mentioned",
    action: "Build a small AWS infra project with Terraform",
    effort: "~12 hrs",
  },
];

// ─── Sub-panel components ─────────────────────────────────────────────────────

function ResumePanel() {
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_220px]">
      {/* Left: score metrics */}
      <div className="space-y-4">
        {/* Headline score */}
        <div className="flex items-end gap-4 border-b border-white/[0.06] pb-5">
          <div>
            <p className="text-label text-[10px] text-[#475569]">
              Overall Resume Score · Sample Data
            </p>
            <div className="mt-1 flex items-baseline gap-2">
              <span className="font-mono text-5xl font-semibold tracking-tight text-white">
                84
              </span>
              <span className="text-sm text-[#475569]">/ 100</span>
            </div>
            <p className="mt-1 text-xs text-[#64748b]">
              Above average · Strong structure · Improve quantified impact
            </p>
          </div>
          {/* Circular ring (SVG) */}
          <div className="ml-auto shrink-0" aria-hidden="true">
            <svg width="72" height="72" viewBox="0 0 72 72">
              <circle
                cx="36"
                cy="36"
                r="30"
                fill="none"
                stroke="rgba(255,255,255,0.05)"
                strokeWidth="6"
              />
              <circle
                cx="36"
                cy="36"
                r="30"
                fill="none"
                stroke="#3b82f6"
                strokeWidth="6"
                strokeDasharray={`${(84 / 100) * 188.5} 188.5`}
                strokeLinecap="round"
                transform="rotate(-90 36 36)"
              />
              <text
                x="36"
                y="40"
                textAnchor="middle"
                fill="#f1f5f9"
                fontSize="14"
                fontWeight="600"
                fontFamily="monospace"
              >
                84%
              </text>
            </svg>
          </div>
        </div>

        {/* Metric bars */}
        <div className="space-y-3.5">
          {RESUME_METRICS.slice(1).map((m) => (
            <div key={m.label}>
              <div className="mb-1.5 flex items-center justify-between">
                <span className="text-[12px] font-medium text-[#cbd5e1]">
                  {m.label}
                </span>
                <span
                  className="font-mono text-[12px] font-semibold"
                  style={{ color: m.color }}
                >
                  {m.value}
                </span>
              </div>
              <div className="h-1 w-full overflow-hidden rounded-full bg-white/[0.06]">
                <div
                  className="h-full rounded-full transition-all"
                  style={{ width: `${m.value}%`, backgroundColor: m.color }}
                />
              </div>
              <p className="mt-1 text-[11px] text-[#475569]">{m.detail}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Right: signal checklist */}
      <div className="rounded-md border border-white/[0.07] bg-[#060d1a] p-4">
        <p className="text-label mb-3 text-[10px] text-[#475569]">
          Section Signals
        </p>
        <div className="space-y-2.5">
          {RESUME_SIGNALS.map((s) => (
            <div key={s.label} className="flex items-center gap-2.5">
              {s.ok ? (
                <CheckCircle2 className="size-3.5 shrink-0 text-[#22d3ee]" />
              ) : (
                <AlertCircle className="size-3.5 shrink-0 text-[#f59e0b]" />
              )}
              <span
                className={cn(
                  "text-[12px]",
                  s.ok ? "text-[#94a3b8]" : "text-[#64748b]"
                )}
              >
                {s.label}
              </span>
            </div>
          ))}
        </div>
        <div className="mt-5 border-t border-white/[0.06] pt-4">
          <p className="text-[10px] text-[#334155]">
            Analysed: sample_resume.pdf · Demo only
          </p>
        </div>
      </div>
    </div>
  );
}

function SkillsPanel() {
  const [activeCategory, setActiveCategory] = useState("prog");
  const cat = SKILL_CATEGORIES.find((c) => c.id === activeCategory)!;

  return (
    <div className="grid gap-6 lg:grid-cols-[160px_1fr]">
      {/* Category tabs (vertical) */}
      <div className="flex flex-row gap-1 overflow-x-auto lg:flex-col lg:overflow-x-visible">
        {SKILL_CATEGORIES.map((c) => {
          const Icon = c.icon;
          return (
            <button
              key={c.id}
              onClick={() => setActiveCategory(c.id)}
              className={cn(
                "flex shrink-0 items-center gap-2 rounded-md px-3 py-2.5 text-left text-[12px] font-medium transition-all",
                activeCategory === c.id
                  ? "bg-white/[0.07] text-[#e2e8f0]"
                  : "text-[#475569] hover:bg-white/[0.04] hover:text-[#94a3b8]"
              )}
            >
              <Icon className="size-3.5 shrink-0" style={{ color: c.color }} />
              <span className="hidden sm:inline lg:inline">{c.label}</span>
            </button>
          );
        })}
      </div>

      {/* Skill list */}
      <div>
        <div className="mb-4 flex items-center justify-between border-b border-white/[0.06] pb-3">
          <p className="text-[13px] font-medium text-[#cbd5e1]">{cat.label}</p>
          <span className="text-label text-[10px] text-[#334155]">
            Sample · Demo
          </span>
        </div>
        <div className="space-y-4">
          {cat.skills.map((s) => (
            <div key={s.name}>
              <div className="mb-1.5 flex items-center justify-between">
                <span className="text-[13px] font-medium text-[#94a3b8]">
                  {s.name}
                </span>
                <span
                  className="font-mono text-[12px] font-semibold"
                  style={{ color: cat.color }}
                >
                  {s.level}%
                </span>
              </div>
              <div className="h-[3px] w-full overflow-hidden rounded-full bg-white/[0.06]">
                <div
                  className="h-full rounded-full"
                  style={{ width: `${s.level}%`, backgroundColor: cat.color }}
                />
              </div>
            </div>
          ))}
        </div>

        {/* Total cluster summary */}
        <div className="mt-6 rounded-md border border-white/[0.07] bg-[#060d1a] px-4 py-3">
          <div className="flex items-center justify-between">
            <p className="text-[12px] text-[#475569]">
              Total extracted skills
            </p>
            <span className="font-mono text-sm font-semibold text-[#e2e8f0]">
              18
            </span>
          </div>
          <div className="mt-2 flex gap-2 flex-wrap">
            {SKILL_CATEGORIES.map((c) => (
              <span
                key={c.id}
                className="rounded px-2 py-0.5 text-[10px] font-medium"
                style={{
                  backgroundColor: `${c.color}18`,
                  color: c.color,
                  border: `1px solid ${c.color}30`,
                }}
              >
                {c.skills.length} {c.label.split(" ")[0]}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function JobsPanel() {
  const [selected, setSelected] = useState(0);
  const job = JOBS[selected];

  return (
    <div className="grid gap-5 lg:grid-cols-[260px_1fr]">
      {/* Job list */}
      <div className="space-y-2">
        {JOBS.map((j, i) => (
          <button
            key={j.title}
            onClick={() => setSelected(i)}
            className={cn(
              "w-full rounded-md border p-3.5 text-left transition-all",
              selected === i
                ? "border-[#3b82f6]/30 bg-[#3b82f6]/[0.07]"
                : "border-white/[0.06] bg-[#060d1a] hover:border-white/[0.1] hover:bg-white/[0.03]"
            )}
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-[13px] font-semibold text-[#e2e8f0]">
                  {j.title}
                </p>
                <p className="mt-0.5 text-[11px] text-[#475569]">
                  {j.company}
                </p>
              </div>
              <span
                className="font-mono text-sm font-bold shrink-0"
                style={{ color: j.scoreColor }}
              >
                {j.score}%
              </span>
            </div>
            <div className="mt-2 h-[2px] w-full overflow-hidden rounded-full bg-white/[0.06]">
              <div
                className="h-full rounded-full"
                style={{ width: `${j.score}%`, backgroundColor: j.scoreColor }}
              />
            </div>
            <p className="mt-1.5 text-[10px]" style={{ color: j.scoreColor }}>
              {j.tier}
            </p>
          </button>
        ))}
        <p className="pt-1 text-[10px] text-[#1e293b]">
          Sample roles · Demo data only
        </p>
      </div>

      {/* Job detail */}
      <div className="rounded-md border border-white/[0.07] bg-[#060d1a] p-5">
        <div className="border-b border-white/[0.06] pb-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h4 className="text-[15px] font-semibold text-[#f1f5f9]">
                {job.title}
              </h4>
              <p className="mt-0.5 text-[12px] text-[#475569]">
                {job.company} · {job.location}
              </p>
            </div>
            <div
              className="flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5"
              style={{ backgroundColor: `${job.scoreColor}18` }}
            >
              <TrendingUp
                className="size-3.5"
                style={{ color: job.scoreColor }}
              />
              <span
                className="font-mono text-sm font-bold"
                style={{ color: job.scoreColor }}
              >
                {job.score}%
              </span>
            </div>
          </div>
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {/* Matched skills */}
          <div>
            <p className="text-label mb-2.5 text-[10px] text-[#22d3ee]">
              Matched Skills
            </p>
            <div className="space-y-1.5">
              {job.matched.map((s) => (
                <div key={s} className="flex items-center gap-2">
                  <CheckCircle2 className="size-3 shrink-0 text-[#22d3ee]" />
                  <span className="text-[12px] text-[#94a3b8]">{s}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Missing requirements */}
          <div>
            <p className="text-label mb-2.5 text-[10px] text-[#f59e0b]">
              Missing Requirements
            </p>
            <div className="space-y-1.5">
              {job.missing.map((s) => (
                <div key={s} className="flex items-center gap-2">
                  <AlertCircle className="size-3 shrink-0 text-[#f59e0b]" />
                  <span className="text-[12px] text-[#64748b]">{s}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Compatibility bar */}
        <div className="mt-5 border-t border-white/[0.06] pt-4">
          <div className="mb-1.5 flex items-center justify-between">
            <span className="text-[11px] text-[#334155]">
              Overall compatibility
            </span>
            <span
              className="font-mono text-[12px] font-semibold"
              style={{ color: job.scoreColor }}
            >
              {job.score}%
            </span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/[0.06]">
            <div
              className="h-full rounded-full transition-all duration-500"
              style={{ width: `${job.score}%`, backgroundColor: job.scoreColor }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

function GapsPanel() {
  return (
    <div className="space-y-4">
      {/* Header row */}
      <div className="hidden grid-cols-[1fr_100px_1fr_1fr_80px] gap-4 border-b border-white/[0.06] pb-2.5 lg:grid">
        {["Skill Gap", "Priority", "Requirement", "Evidence", "Est. Effort"].map(
          (h) => (
            <p key={h} className="text-label text-[10px] text-[#334155]">
              {h}
            </p>
          )
        )}
      </div>

      {/* Gap rows */}
      {GAP_ITEMS.map((g, i) => (
        <div
          key={g.skill}
          className={cn(
            "rounded-md border border-white/[0.06] bg-[#060d1a] p-4 lg:rounded-none lg:border-0 lg:bg-transparent lg:p-0",
            i !== 0 && "lg:border-t lg:border-white/[0.05] lg:pt-4"
          )}
        >
          {/* Mobile layout */}
          <div className="lg:hidden">
            <div className="flex items-start justify-between gap-3">
              <p className="text-[13px] font-semibold text-[#e2e8f0]">
                {g.skill}
              </p>
              <span
                className="shrink-0 rounded px-2 py-0.5 text-[10px] font-semibold"
                style={{
                  color: g.priorityColor,
                  backgroundColor: `${g.priorityColor}18`,
                  border: `1px solid ${g.priorityColor}30`,
                }}
              >
                {g.priority}
              </span>
            </div>
            <div className="mt-3 space-y-2">
              <p className="text-[11px] text-[#475569]">
                <span className="text-[#334155]">Target: </span>
                {g.target}
              </p>
              <p className="text-[11px] text-[#475569]">
                <span className="text-[#334155]">Evidence: </span>
                {g.evidence}
              </p>
              <div className="flex items-start gap-2 rounded border border-[#3b82f6]/15 bg-[#3b82f6]/[0.06] px-3 py-2">
                <BookOpen className="mt-0.5 size-3 shrink-0 text-[#3b82f6]" />
                <p className="text-[11px] text-[#64748b]">{g.action}</p>
              </div>
            </div>
          </div>

          {/* Desktop layout */}
          <div className="hidden grid-cols-[1fr_100px_1fr_1fr_80px] gap-4 items-start lg:grid">
            <p className="text-[13px] font-medium text-[#cbd5e1]">{g.skill}</p>
            <span
              className="inline-flex w-fit items-center rounded px-2 py-0.5 text-[10px] font-semibold"
              style={{
                color: g.priorityColor,
                backgroundColor: `${g.priorityColor}18`,
                border: `1px solid ${g.priorityColor}30`,
              }}
            >
              {g.priority}
            </span>
            <p className="text-[12px] text-[#475569]">{g.target}</p>
            <p className="text-[12px] text-[#475569]">{g.evidence}</p>
            <p className="font-mono text-[11px] text-[#334155]">{g.effort}</p>
          </div>

          {/* Action row (desktop) */}
          <div className="mt-2 hidden items-center gap-1.5 lg:flex">
            <ChevronRight className="size-3 shrink-0 text-[#1e3a5f]" />
            <p className="text-[11px] text-[#334155]">{g.action}</p>
          </div>
        </div>
      ))}

      <div className="border-t border-white/[0.04] pt-3">
        <p className="text-[10px] text-[#1e293b]">
          Gap analysis · Sample demonstration data · Not derived from a real
          resume
        </p>
      </div>
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────

export function ProductShowcase() {
  const [activeTab, setActiveTab] = useState<TabId>("resume");

  const panelMap: Record<TabId, React.ReactNode> = {
    resume: <ResumePanel />,
    skills: <SkillsPanel />,
    jobs: <JobsPanel />,
    gaps: <GapsPanel />,
  };

  return (
    <section
      id="product-demo"
      className="relative bg-[#050811] py-24 sm:py-32"
      aria-label="Interactive product demonstration"
    >
      {/* Editorial grid background */}
      <div className="editorial-grid pointer-events-none absolute inset-0 opacity-50" />

      {/* Top separator */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-white/[0.07] to-transparent" />

      <div className="relative mx-auto max-w-6xl px-5 sm:px-6">
        {/* Section header */}
        <div className="mb-14">
          <p className="text-label mb-4 text-xs text-[#3b82f6]">
            Product Intelligence
          </p>
          <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <h2 className="text-display-sm text-[#f1f5f9]">
              See what CareerLens
              <br />
              <span className="text-[#3b82f6]">actually does.</span>
            </h2>
            <p className="max-w-xs text-[0.9375rem] leading-relaxed text-[#475569]">
              Every panel below runs on sample demonstration data. No resume
              uploaded. No real AI processing.
            </p>
          </div>
        </div>

        {/* Product shell */}
        <div className="overflow-hidden rounded-xl border border-white/[0.08] bg-[#0b1120] shadow-2xl shadow-black/70">

          {/* Shell chrome bar */}
          <div className="flex items-center gap-2 border-b border-white/[0.07] bg-[#060d1a] px-4 py-3">
            <span className="size-2.5 rounded-full bg-white/[0.1]" />
            <span className="size-2.5 rounded-full bg-white/[0.1]" />
            <span className="size-2.5 rounded-full bg-white/[0.1]" />
            <div className="ml-3 flex h-5 flex-1 items-center rounded bg-white/[0.04] px-3">
              <span className="font-mono text-[10px] text-[#1e3a5f]">
                careerlens.ai / dashboard / resume-analyzer
              </span>
            </div>
            <span className="ml-auto rounded bg-[#3b82f6]/15 px-2 py-0.5 text-[10px] font-semibold text-[#3b82f6]">
              SAMPLE DATA
            </span>
          </div>

          {/* Tab bar */}
          <div
            role="tablist"
            aria-label="Product demonstration tabs"
            className="flex overflow-x-auto border-b border-white/[0.07] bg-[#060d1a]"
          >
            {TABS.map((tab) => (
              <button
                key={tab.id}
                role="tab"
                aria-selected={activeTab === tab.id}
                aria-controls={`panel-${tab.id}`}
                id={`tab-${tab.id}`}
                onClick={() => setActiveTab(tab.id)}
                className={cn(
                  "relative shrink-0 px-5 py-3.5 text-[12px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[#3b82f6]",
                  activeTab === tab.id
                    ? "text-[#e2e8f0]"
                    : "text-[#475569] hover:text-[#94a3b8]"
                )}
              >
                {/* Active indicator line */}
                {activeTab === tab.id && (
                  <span className="absolute inset-x-0 bottom-0 h-px bg-[#3b82f6]" />
                )}
                <span className="sm:hidden">{tab.shortLabel}</span>
                <span className="hidden sm:inline">{tab.label}</span>
              </button>
            ))}
          </div>

          {/* Panel content */}
          <div className="p-6 sm:p-8">
            {TABS.map((tab) => (
              <div
                key={tab.id}
                role="tabpanel"
                id={`panel-${tab.id}`}
                aria-labelledby={`tab-${tab.id}`}
                hidden={activeTab !== tab.id}
                className={cn(
                  "transition-opacity duration-200",
                  activeTab === tab.id ? "opacity-100" : "opacity-0"
                )}
              >
                {panelMap[tab.id]}
              </div>
            ))}
          </div>

          {/* Shell footer */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.06] bg-[#060d1a] px-6 py-3">
            <p className="text-[10px] text-[#1e293b]">
              All data shown is fabricated sample content for demonstration
              purposes only.
            </p>
            <a
              href="/dashboard"
              className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#3b82f6] transition-colors hover:text-[#60a5fa]"
            >
              Open full dashboard
              <ArrowRight className="size-3" />
            </a>
          </div>
        </div>
      </div>

      {/* Bottom fade */}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-[#050811] to-transparent" />
    </section>
  );
}
