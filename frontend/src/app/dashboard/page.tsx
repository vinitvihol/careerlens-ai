import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Briefcase,
  CheckCircle2,
  Compass,
  FileText,
  Info,
  Sparkles,
  Target,
  TrendingUp,
} from "lucide-react";

import { BackendHealthPanel } from "@/components/dashboard/backend-health-panel";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Separator } from "@/components/ui/separator";
import {
  DEMO_APPLICATION_STATS,
  DEMO_CAREER_PROGRESS,
  DEMO_JOB_MATCH_SUMMARY,
  DEMO_PROFILE,
  DEMO_RECENT_ACTIVITY,
  DEMO_RECOMMENDED_JOBS,
  DEMO_RESUME_SCORE,
} from "@/lib/demo-data";
import { cn } from "cn";

export default function DashboardOverviewPage() {
  return (
    <div className="mx-auto max-w-7xl space-y-6">
      {/* Transparent Demonstration Data Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-800 dark:text-amber-200">
        <div className="flex items-center gap-2.5">
          <Info className="size-4 shrink-0" />
          <span>
            <strong>Demonstration Mode:</strong> Career scores, job matches, and
            application stats below are sample UI fixtures. Real ML parsing and
            PostgreSQL storage will be integrated in upcoming milestones.
          </span>
        </div>
        <Link
          href="/dashboard/settings"
          className="font-medium underline underline-offset-4 hover:opacity-80"
        >
          View API &amp; System Status
        </Link>
      </div>

      {/* Welcome Section */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-border bg-card p-6">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant="outline"
              className="border-primary/30 bg-primary/10 text-primary"
            >
              Sample Workspace
            </Badge>
            <span className="text-xs text-muted-foreground">
              Target Track: {DEMO_PROFILE.targetRole}
            </span>
          </div>
          <h2 className="text-2xl font-semibold tracking-tight text-foreground">
            Welcome back, {DEMO_PROFILE.name}
          </h2>
          <p className="text-sm text-muted-foreground">
            Active sample resume:{" "}
            <span className="font-mono text-xs text-foreground">
              {DEMO_PROFILE.resumeFileName}
            </span>{" "}
            · {DEMO_PROFILE.lastAnalyzedLabel}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            href="/dashboard/resume-analyzer"
            className={cn(buttonVariants({ variant: "outline", size: "sm" }), "gap-1.5")}
          >
            <FileText className="size-4" />
            Resume Analyzer
          </Link>
          <Link
            href="/dashboard/job-matching"
            className={cn(buttonVariants({ size: "sm" }), "gap-1.5")}
          >
            Explore Matches
            <ArrowRight className="size-3.5" />
          </Link>
        </div>
      </section>

      {/* Application Statistics Row */}
      <section
        aria-label="Application statistics"
        className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        {DEMO_APPLICATION_STATS.map((stat) => (
          <Card key={stat.label} className="border-border/80">
            <CardHeader className="pb-2">
              <CardDescription className="text-xs font-medium">
                {stat.label}
              </CardDescription>
              <CardTitle className="text-2xl font-semibold tabular-nums">
                {stat.value}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xs text-muted-foreground">{stat.change}</p>
            </CardContent>
          </Card>
        ))}
      </section>

      {/* Resume Score + Job Match Summary Row */}
      <section className="grid gap-6 lg:grid-cols-12">
        {/* Resume Score Summary Card */}
        <Card className="border-border/80 lg:col-span-6">
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div className="space-y-1">
              <CardTitle className="flex items-center gap-2 text-base">
                <FileText className="size-4 text-primary" />
                Resume Score Summary
              </CardTitle>
              <CardDescription>{DEMO_RESUME_SCORE.benchmarkNote}</CardDescription>
            </div>
            <Badge variant="outline" className="text-xs">
              Sample Score
            </Badge>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="flex items-baseline gap-2">
              <span className="text-4xl font-semibold tracking-tight tabular-nums text-foreground">
                {DEMO_RESUME_SCORE.overall}
              </span>
              <span className="text-sm text-muted-foreground">/ 100 overall</span>
            </div>

            <div className="space-y-3.5">
              {DEMO_RESUME_SCORE.metrics.map((metric) => (
                <div key={metric.label} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-muted-foreground">{metric.label}</span>
                    <span className="font-medium tabular-nums text-foreground">
                      {metric.score}%
                    </span>
                  </div>
                  <Progress value={metric.score} />
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* Job Match Summary Card */}
        <Card className="border-border/80 lg:col-span-6">
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div className="space-y-1">
              <CardTitle className="flex items-center gap-2 text-base">
                <Target className="size-4 text-[var(--brand-violet)]" />
                Job Match Summary
              </CardTitle>
              <CardDescription>
                Compatibility snapshot across curated target roles (demo)
              </CardDescription>
            </div>
            <Badge variant="outline" className="text-xs">
              Sample Matches
            </Badge>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-lg border border-border bg-background/60 p-3">
                <p className="text-xs text-muted-foreground">Total Matches</p>
                <p className="mt-1 text-2xl font-semibold tabular-nums">
                  {DEMO_JOB_MATCH_SUMMARY.totalMatches}
                </p>
              </div>
              <div className="rounded-lg border border-border bg-background/60 p-3">
                <p className="text-xs text-muted-foreground">High Fit (80%+)</p>
                <p className="mt-1 text-2xl font-semibold tabular-nums text-primary">
                  {DEMO_JOB_MATCH_SUMMARY.highCompatibilityCount}
                </p>
              </div>
              <div className="rounded-lg border border-border bg-background/60 p-3">
                <p className="text-xs text-muted-foreground">Top Score</p>
                <p className="mt-1 text-2xl font-semibold tabular-nums text-emerald-500">
                  {DEMO_JOB_MATCH_SUMMARY.topCompatibility}%
                </p>
              </div>
            </div>

            <div className="rounded-lg border border-border bg-muted/30 p-4 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-medium text-primary">
                  <Sparkles className="size-3.5" />
                  Highest Compatibility Opportunity
                </span>
                <span className="text-xs font-semibold tabular-nums text-emerald-500">
                  {DEMO_JOB_MATCH_SUMMARY.topCompatibility}% Match
                </span>
              </div>
              <p className="text-sm font-semibold text-foreground">
                {DEMO_JOB_MATCH_SUMMARY.topRoleTitle}
              </p>
              <p className="text-xs text-muted-foreground">
                {DEMO_JOB_MATCH_SUMMARY.topCompany} · Strong alignment on Python,
                FastAPI, and Scikit-learn fundamentals.
              </p>
            </div>

            <div className="flex justify-end">
              <Link
                href="/dashboard/job-discovery"
                className={cn(buttonVariants({ variant: "outline", size: "sm" }), "gap-1.5")}
              >
                <Compass className="size-3.5" />
                Open Job Discovery
              </Link>
            </div>
          </CardContent>
        </Card>
      </section>

      {/* Recommended Jobs Preview + Recent Activity */}
      <section className="grid gap-6 lg:grid-cols-12">
        {/* Recommended Jobs Preview */}
        <Card className="border-border/80 lg:col-span-7">
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div className="space-y-1">
              <CardTitle className="flex items-center gap-2 text-base">
                <Briefcase className="size-4 text-primary" />
                Recommended Jobs Preview
              </CardTitle>
              <CardDescription>
                Sample role matches with matched skills and flagged gaps
              </CardDescription>
            </div>
            <Link
              href="/dashboard/job-matching"
              className="text-xs font-medium text-primary hover:underline"
            >
              View module
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {DEMO_RECOMMENDED_JOBS.map((job) => (
              <div
                key={job.id}
                className="rounded-lg border border-border/80 bg-background/50 p-4 space-y-3"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-foreground">
                      {job.title}
                    </h3>
                    <p className="text-xs text-muted-foreground">
                      {job.company} · {job.location} · {job.workMode} · {job.postedAgo}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-md bg-primary/12 px-2.5 py-1 text-xs font-semibold text-primary tabular-nums">
                    <TrendingUp className="size-3.5" />
                    {job.matchScore}% Fit
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  {job.matchedSkills.map((skill) => (
                    <span
                      key={skill}
                      className="inline-flex items-center gap-1 rounded border border-border bg-card px-2 py-0.5 text-[11px] text-foreground"
                    >
                      <CheckCircle2 className="size-3 text-emerald-500" />
                      {skill}
                    </span>
                  ))}
                  {job.missingSkills.map((gap) => (
                    <span
                      key={gap}
                      className="inline-flex items-center rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-700 dark:text-amber-300"
                    >
                      Gap: {gap}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        {/* Recent Activity */}
        <Card className="border-border/80 lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Activity className="size-4 text-primary" />
              Recent Activity
            </CardTitle>
            <CardDescription>Sample timeline of career workspace events</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {DEMO_RECENT_ACTIVITY.map((item, idx) => (
              <div key={item.id}>
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-medium text-foreground">{item.title}</p>
                    <span className="shrink-0 text-[11px] text-muted-foreground">
                      {item.timestamp}
                    </span>
                  </div>
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    {item.detail}
                  </p>
                </div>
                {idx < DEMO_RECENT_ACTIVITY.length - 1 && (
                  <Separator className="mt-4" />
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      </section>

      {/* Career Progress + Live Backend Health */}
      <section className="grid gap-6 lg:grid-cols-12">
        <Card className="border-border/80 lg:col-span-6">
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div className="space-y-1">
              <CardTitle className="text-base">Career Progress</CardTitle>
              <CardDescription>
                Sample skill readiness tracks toward target engineering roles
              </CardDescription>
            </div>
            <Link
              href="/dashboard/skill-gap-analysis"
              className="text-xs font-medium text-primary hover:underline"
            >
              Skill gaps
            </Link>
          </CardHeader>
          <CardContent className="space-y-4">
            {DEMO_CAREER_PROGRESS.map((track) => (
              <div
                key={track.id}
                className="rounded-lg border border-border/70 bg-background/50 p-3.5 space-y-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-medium text-foreground">
                      {track.title}
                    </p>
                    <p className="text-xs text-muted-foreground">{track.target}</p>
                  </div>
                  <Badge variant="outline" className="text-[11px]">
                    {track.statusLabel}
                  </Badge>
                </div>
                <div className="flex items-center gap-3">
                  <Progress value={track.progress} className="flex-1" />
                  <span className="text-xs font-medium tabular-nums text-foreground">
                    {track.progress}%
                  </span>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <div className="lg:col-span-6">
          <BackendHealthPanel />
        </div>
      </section>
    </div>
  );
}
