import {
  CheckCircle2,
  FileText,
  Sparkles,
  Target,
  TrendingUp,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";

const PREVIEW_MATCHES = [
  {
    role: "Junior Machine Learning Engineer",
    company: "Northstar Labs",
    score: 91,
    gap: "MLflow",
  },
  {
    role: "Full-Stack Software Engineer",
    company: "Veloce Analytics",
    score: 86,
    gap: "PostgreSQL Indexing",
  },
  {
    role: "Backend Python Engineer",
    company: "CloudScale AI",
    score: 81,
    gap: "Redis",
  },
];

export function ProductPreview() {
  return (
    <div className="rounded-xl border border-border bg-card shadow-xl shadow-black/15 dark:shadow-black/40 overflow-hidden">
      {/* Window Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-muted/40 px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5" aria-hidden="true">
            <span className="size-2.5 rounded-full bg-rose-500/70" />
            <span className="size-2.5 rounded-full bg-amber-500/70" />
            <span className="size-2.5 rounded-full bg-emerald-500/70" />
          </div>
          <span className="ml-2 font-mono text-xs text-muted-foreground">
            careerlens.ai/dashboard
          </span>
        </div>
        <Badge
          variant="outline"
          className="border-primary/30 bg-primary/10 text-primary text-[11px]"
        >
          UI Preview · Sample Data
        </Badge>
      </div>

      {/* Preview Body */}
      <div className="grid gap-4 p-5 sm:grid-cols-12">
        {/* Left Metric Column */}
        <div className="space-y-4 sm:col-span-5">
          <div className="rounded-lg border border-border bg-background/60 p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-muted-foreground">
                Resume Compatibility
              </span>
              <FileText className="size-4 text-primary" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-3xl font-semibold tracking-tight text-foreground">
                84
              </span>
              <span className="text-sm text-muted-foreground">/ 100</span>
            </div>
            <Progress value={84} className="mt-3" />
            <p className="mt-2 text-xs text-muted-foreground">
              Sample resume: <span className="text-foreground">Alex_Rivera_2026.pdf</span>
            </p>
          </div>

          <div className="rounded-lg border border-border bg-background/60 p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-muted-foreground">
                Extracted Skill Coverage
              </span>
              <Sparkles className="size-4 text-[var(--brand-violet)]" />
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {["Python", "FastAPI", "TypeScript", "Next.js", "Scikit-learn"].map(
                (skill) => (
                  <span
                    key={skill}
                    className="inline-flex items-center gap-1 rounded-md border border-border bg-muted/60 px-2 py-0.5 text-xs font-medium text-foreground"
                  >
                    <CheckCircle2 className="size-3 text-emerald-500" />
                    {skill}
                  </span>
                )
              )}
            </div>
          </div>
        </div>

        {/* Right Matches Column */}
        <div className="space-y-3 sm:col-span-7">
          <div className="rounded-lg border border-border bg-background/60 p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-muted-foreground">
                  Top Matched Opportunities
                </p>
                <p className="text-sm font-semibold text-foreground">
                  Ranked by skill &amp; role alignment
                </p>
              </div>
              <Target className="size-4 text-primary" />
            </div>

            <div className="mt-3 space-y-2.5">
              {PREVIEW_MATCHES.map((job) => (
                <div
                  key={job.role}
                  className="flex items-center justify-between gap-3 rounded-md border border-border/80 bg-card px-3 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-foreground">
                      {job.role}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {job.company} · Gap:{" "}
                      <span className="text-amber-600 dark:text-amber-400">
                        {job.gap}
                      </span>
                    </p>
                  </div>
                  <div className="shrink-0 text-right">
                    <span className="inline-flex items-center gap-1 rounded-md bg-primary/12 px-2 py-0.5 text-xs font-semibold text-primary tabular-nums">
                      <TrendingUp className="size-3" />
                      {job.score}%
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
