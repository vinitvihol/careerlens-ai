import Link from "next/link";
import { ArrowRight, FileSearch } from "lucide-react";

import { OpticalAperture, Reveal } from "@/components/motion";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "cn";

export function ClosingCtaSection() {
  return (
    <section
      className="relative border-t border-border bg-background py-20 sm:py-28"
      aria-label="Workspace call to action"
    >
      <div className="mx-auto max-w-6xl px-5 sm:px-6">
        <Reveal>
          <div className="surface-optical relative overflow-hidden rounded-2xl border border-border-strong bg-card p-8 sm:p-12 lg:p-16">
            <div className="optical-dots pointer-events-none absolute inset-0 opacity-50" />

            <div className="relative flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
              <div className="max-w-xl space-y-4">
                <div className="inline-flex items-center gap-3">
                  <OpticalAperture size="sm" variant="ambient" />
                  <p className="text-label text-primary">
                    Ready to inspect the live workspace
                  </p>
                </div>
                <h2 className="text-display-sm text-foreground">
                  See your career clearly.
                </h2>
                <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
                  Upload a PDF resume for real PyMuPDF structured parsing or explore live
                  job postings indexed inside PostgreSQL 18.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <Link
                  href="/dashboard/resume-analyzer"
                  className={cn(
                    buttonVariants({ size: "lg" }),
                    "optical-interactive h-11 gap-2 px-6 text-sm font-semibold"
                  )}
                >
                  <FileSearch className="size-4" />
                  Launch Resume Analyzer
                </Link>
                <Link
                  href="/dashboard/job-discovery"
                  className={cn(
                    buttonVariants({ variant: "outline", size: "lg" }),
                    "optical-interactive h-11 gap-2 border-border-strong bg-surface-2 px-6 text-sm font-medium text-foreground hover:bg-surface-3"
                  )}
                >
                  Browse Job Discovery
                  <ArrowRight className="size-4" />
                </Link>
              </div>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
