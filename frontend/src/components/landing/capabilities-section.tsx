import Link from "next/link";
import { ArrowUpRight } from "lucide-react";

import { Reveal, StaggerItem } from "@/components/motion";
import { cn } from "cn";

interface CapabilityRow {
  index: string;
  title: string;
  status: "Live" | "Planned";
  description: string;
  detail: string;
  href?: string;
  ctaLabel?: string;
}

const CAPABILITIES: CapabilityRow[] = [
  {
    index: "01",
    title: "Resume Intelligence",
    status: "Live",
    description:
      "Upload PDF resumes securely with XHR progress, run server-side PyMuPDF multi-page text extraction, and inspect structured candidate identity, skills, education, and experience.",
    detail: "Authenticated per-user PostgreSQL persistence & raw text inspector.",
    href: "/dashboard/resume-analyzer",
    ctaLabel: "Open Resume Analyzer",
  },
  {
    index: "02",
    title: "Live Job Discovery",
    status: "Live",
    description:
      "Browse and query real PostgreSQL job listings with debounced server-side keyword search, structured skill filters, sorting, pagination, and full formatted role dossiers.",
    detail: "Backed by FastAPI parameterized SQLAlchemy queries & Remotive ingestion.",
    href: "/dashboard/job-discovery",
    ctaLabel: "Open Job Discovery",
  },
  {
    index: "03",
    title: "Semantic Job Matching",
    status: "Planned",
    description:
      "Score resume-to-job compatibility across skill overlap and domain context using transparent Scikit-learn and Sentence Transformer pipelines.",
    detail: "Scheduled ML milestone — no fabricated match scores on live routes.",
  },
  {
    index: "04",
    title: "Skill Gaps & Application Tracking",
    status: "Planned",
    description:
      "Rank recurring missing requirements against target roles and track submitted applications tied to exact uploaded resume versions.",
    detail: "PostgreSQL schema ready; UI & scoring endpoints upcoming.",
  },
];

export function CapabilitiesSection() {
  return (
    <section
      id="capabilities"
      className="relative border-t border-border bg-background py-20 sm:py-28"
      aria-label="Platform capabilities"
    >
      <div className="mx-auto grid max-w-6xl gap-12 px-5 sm:px-6 lg:grid-cols-[380px_1fr] lg:gap-16">
        {/* Left editorial thesis */}
        <Reveal className="lg:sticky lg:top-24 lg:self-start">
          <p className="text-label mb-3.5 text-primary">
            Capabilities &amp; Architecture
          </p>
          <h2 className="text-display-sm text-foreground">
            Built for career clarity, not keyword noise.
          </h2>
          <p className="mt-4 text-sm leading-relaxed text-muted-foreground">
            CareerLens AI separates verified PyMuPDF extraction and live PostgreSQL
            discovery from upcoming ML matching milestones—so every number inside the
            workspace reflects real stored data.
          </p>
        </Reveal>

        {/* Right numbered architectural rows */}
        <div className="divide-y divide-border border-y border-border">
          {CAPABILITIES.map((item, idx) => (
            <StaggerItem key={item.index} index={idx} stepMs={60} maxDelayMs={240}>
              <div className="py-7 first:pt-6 last:pb-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3.5">
                    <span className="font-mono text-xs font-semibold text-primary">
                      {item.index}
                    </span>
                    <h3 className="font-heading text-lg font-semibold tracking-tight text-foreground">
                      {item.title}
                    </h3>
                  </div>

                  <span
                    className={cn(
                      "rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider",
                      item.status === "Live"
                        ? "border-primary/35 bg-primary/10 text-primary"
                        : "border-border-strong bg-surface-2 text-muted-foreground"
                    )}
                  >
                    {item.status}
                  </span>
                </div>

                <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground">
                  {item.description}
                </p>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                  <p className="font-mono text-xs text-muted-foreground">
                    {item.detail}
                  </p>

                  {item.href && item.ctaLabel && (
                    <Link
                      href={item.href}
                      className="inline-flex items-center gap-1 text-xs font-medium text-primary transition-colors hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
                    >
                      <span>{item.ctaLabel}</span>
                      <ArrowUpRight className="size-3.5" />
                    </Link>
                  )}
                </div>
              </div>
            </StaggerItem>
          ))}
        </div>
      </div>
    </section>
  );
}
