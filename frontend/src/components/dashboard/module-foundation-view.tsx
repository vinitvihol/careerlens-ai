import Link from "next/link";
import { ArrowRight, Clock, Compass, FileSearch, Layers } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "cn";

interface ModuleFoundationViewProps {
  title: string;
  description: string;
  plannedMilestone: string;
  capabilities: string[];
  previewNotice: string;
  children?: React.ReactNode;
}

export function ModuleFoundationView({
  title,
  description,
  plannedMilestone,
  capabilities,
  previewNotice,
  children,
}: ModuleFoundationViewProps) {
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-border bg-card p-6">
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant="outline"
              className="border-[var(--brand-violet)]/35 bg-[var(--brand-violet)]/10 text-[var(--brand-violet)]"
            >
              {plannedMilestone}
            </Badge>
            <Badge
              variant="outline"
              className="border-border-strong bg-surface-2 text-muted-foreground"
            >
              Roadmap Module
            </Badge>
          </div>
          <h1 className="font-heading text-2xl font-semibold tracking-tight text-foreground">
            {title}
          </h1>
          <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
            {description}
          </p>
        </div>

        <Link
          href="/dashboard"
          className={cn(
            buttonVariants({ variant: "outline", size: "sm" }),
            "gap-1.5 border-border-strong bg-surface-2 hover:bg-surface-3"
          )}
        >
          Back to Overview
          <ArrowRight className="size-3.5" />
        </Link>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <section className="rounded-xl border border-border bg-card p-6">
          <h2 className="flex items-center gap-2 font-heading text-base font-semibold text-foreground">
            <Layers className="size-4 text-primary" />
            Planned Module Scope
          </h2>
          <p className="mt-1 text-xs text-muted-foreground">
            Capabilities scheduled for this workspace module
          </p>
          <ul className="mt-4 divide-y divide-border/70">
            {capabilities.map((item, idx) => (
              <li
                key={item}
                className="flex items-start gap-3 py-3 text-sm leading-relaxed text-muted-foreground first:pt-0 last:pb-0"
              >
                <span className="mt-0.5 font-mono text-xs font-semibold text-primary">
                  {String(idx + 1).padStart(2, "0")}
                </span>
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="flex flex-col justify-between gap-4 rounded-xl border border-border bg-card p-6">
          <div className="space-y-3">
            <h2 className="flex items-center gap-2 font-heading text-base font-semibold text-foreground">
              <Clock className="size-4 text-[var(--brand-cyan)]" />
              Implementation Status
            </h2>
            <div className="rounded-lg border border-dashed border-border-strong bg-surface-2 p-4 text-sm leading-relaxed text-muted-foreground">
              {previewNotice}
            </div>
            <p className="text-xs text-muted-foreground">
              No simulated AI outputs or fake database records are displayed on this page.
            </p>
          </div>

          <div className="flex flex-wrap gap-2 border-t border-border pt-4">
            <Link
              href="/dashboard/resume-analyzer"
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "gap-1.5"
              )}
            >
              <FileSearch className="size-3.5 text-primary" />
              Open Resume Analyzer
            </Link>
            <Link
              href="/dashboard/job-discovery"
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "gap-1.5"
              )}
            >
              <Compass className="size-3.5 text-[var(--brand-cyan)]" />
              Open Job Discovery
            </Link>
          </div>
        </section>
      </div>

      {children}
    </div>
  );
}
