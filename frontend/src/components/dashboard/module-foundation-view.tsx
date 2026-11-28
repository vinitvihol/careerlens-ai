import Link from "next/link";
import { ArrowRight, Clock, Layers } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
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
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant="outline"
              className="border-primary/30 bg-primary/10 text-primary"
            >
              {plannedMilestone}
            </Badge>
            <Badge
              variant="outline"
              className="border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300"
            >
              Foundation Shell · Not Yet Active
            </Badge>
          </div>
          <h2 className="text-2xl font-semibold tracking-tight text-foreground">
            {title}
          </h2>
          <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
            {description}
          </p>
        </div>

        <Link
          href="/dashboard"
          className={cn(buttonVariants({ variant: "outline", size: "sm" }), "gap-1.5")}
        >
          Back to Overview
          <ArrowRight className="size-3.5" />
        </Link>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <Card className="border-border/80">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Layers className="size-4 text-primary" />
              Planned Module Scope
            </CardTitle>
            <CardDescription>
              Capabilities reserved for this section in upcoming milestones
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2.5 text-sm text-muted-foreground">
              {capabilities.map((item) => (
                <li key={item} className="flex items-start gap-2.5">
                  <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-primary" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card className="border-border/80">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Clock className="size-4 text-[var(--brand-violet)]" />
              Current Implementation Status
            </CardTitle>
            <CardDescription>Honest status of backend &amp; ML integration</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="rounded-lg border border-dashed border-border bg-muted/30 p-4 text-sm leading-relaxed text-muted-foreground">
              {previewNotice}
            </div>
            <p className="text-xs text-muted-foreground">
              No simulated AI outputs or fake database saves are performed on this page.
            </p>
          </CardContent>
        </Card>
      </div>

      {children}
    </div>
  );
}
