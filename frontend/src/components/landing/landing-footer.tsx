import Link from "next/link";

import { ApiStatusBadge } from "@/components/layout/api-status-badge";
import { BrandLogo } from "@/components/layout/brand-logo";

export function LandingFooter() {
  return (
    <footer className="border-t border-border bg-surface-1/60">
      <div className="mx-auto max-w-6xl px-5 py-12 sm:px-6">
        <div className="grid gap-10 md:grid-cols-[1.4fr_1fr_1fr_auto]">
          <div className="space-y-3">
            <BrandLogo />
            <p className="max-w-xs text-sm text-muted-foreground">
              Your career. Seen differently.
            </p>
            <p className="max-w-sm text-xs leading-relaxed text-muted-foreground">
              Landing-page hero and showcase panels display clearly labelled sample
              illustrations. Live PostgreSQL &amp; PyMuPDF features operate inside the
              authenticated workspace.
            </p>
          </div>

          <div className="space-y-3">
            <p className="text-label text-[10px] text-muted-foreground">Overview</p>
            <ul className="space-y-2 text-sm text-muted-foreground">
              <li>
                <a
                  href="#product-demo"
                  className="transition-colors hover:text-foreground"
                >
                  Product Showcase
                </a>
              </li>
              <li>
                <a
                  href="#capabilities"
                  className="transition-colors hover:text-foreground"
                >
                  Capabilities &amp; Status
                </a>
              </li>
              <li>
                <a
                  href="#workflow"
                  className="transition-colors hover:text-foreground"
                >
                  Architecture Pipeline
                </a>
              </li>
            </ul>
          </div>

          <div className="space-y-3">
            <p className="text-label text-[10px] text-muted-foreground">Workspace</p>
            <ul className="space-y-2 text-sm text-muted-foreground">
              <li>
                <Link
                  href="/dashboard"
                  className="transition-colors hover:text-foreground"
                >
                  Overview Dashboard
                </Link>
              </li>
              <li>
                <Link
                  href="/dashboard/resume-analyzer"
                  className="transition-colors hover:text-foreground"
                >
                  Resume Analyzer (Live)
                </Link>
              </li>
              <li>
                <Link
                  href="/dashboard/job-discovery"
                  className="transition-colors hover:text-foreground"
                >
                  Job Discovery (Live)
                </Link>
              </li>
              <li>
                <Link
                  href="/dashboard/settings"
                  className="transition-colors hover:text-foreground"
                >
                  System &amp; API Settings
                </Link>
              </li>
            </ul>
          </div>

          <div className="flex flex-col items-start gap-2 md:items-end">
            <p className="text-label text-[10px] text-muted-foreground">
              Backend Health
            </p>
            <ApiStatusBadge />
          </div>
        </div>

        <div className="mt-10 flex flex-wrap items-center justify-between gap-4 border-t border-border pt-6 text-xs text-muted-foreground">
          <p>CareerLens AI · Portfolio Engineering Project</p>
          <p className="font-mono">
            Next.js 16 · FastAPI · PostgreSQL 18 · PyMuPDF
          </p>
        </div>
      </div>
    </footer>
  );
}
