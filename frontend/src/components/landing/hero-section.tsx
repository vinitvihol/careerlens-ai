import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { HeroOpticalStage } from "@/components/landing/hero-optical-stage";
import { Reveal } from "@/components/motion";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "cn";

export function HeroSection() {
  return (
    <section className="relative overflow-hidden bg-background pt-14">
      {/* Optical dot-grid background (adapts cleanly to both dark & light themes) */}
      <div className="optical-dots pointer-events-none absolute inset-0" />

      {/* Restrained directional optical luminescence */}
      <div className="pointer-events-none absolute left-1/4 top-1/3 h-[480px] w-[480px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-primary/[0.07] blur-[120px]" />

      <div className="relative mx-auto grid min-h-[calc(100vh-56px)] max-w-6xl grid-cols-1 items-center gap-12 px-5 py-14 sm:px-6 lg:grid-cols-2 lg:py-20">
        {/* Left column: Editorial copy */}
        <div className="order-2 max-w-[540px] lg:order-1">
          <Reveal immediate distance="sm" delayMs={0}>
            <p className="text-label mb-6 text-primary">
              Career Intelligence Platform
            </p>
          </Reveal>

          <Reveal immediate distance="md" delayMs={60}>
            <h1 className="text-display text-foreground">
              Your career.{" "}
              <span className="block text-primary">Seen</span>
              <span className="block">differently.</span>
            </h1>
          </Reveal>

          <Reveal immediate distance="sm" delayMs={120}>
            <p className="mt-6 max-w-md text-[1.0625rem] leading-relaxed text-muted-foreground">
              CareerLens AI extracts structured career evidence from PDF resumes via
              PyMuPDF and indexes real opportunities inside PostgreSQL — built for clarity,
              never fabricated metrics.
            </p>
          </Reveal>

          <Reveal immediate distance="sm" delayMs={170}>
            <div className="mt-9 flex flex-wrap items-center gap-3.5">
              <Link
                href="/dashboard"
                className={cn(
                  buttonVariants({ size: "lg" }),
                  "optical-interactive h-11 gap-2.5 px-6 text-[0.9375rem] font-semibold"
                )}
              >
                Get Started
                <ArrowRight className="size-4" />
              </Link>
              <a
                href="#product-demo"
                className={cn(
                  buttonVariants({ variant: "outline", size: "lg" }),
                  "optical-interactive h-11 border-border-strong bg-surface-2 px-6 text-[0.9375rem] font-medium text-foreground hover:bg-surface-3"
                )}
              >
                Explore Product
              </a>
            </div>
          </Reveal>

          {/* Editorial architecture fact strip */}
          <Reveal immediate distance="sm" delayMs={220}>
            <div className="mt-12 grid grid-cols-3 gap-6 border-t border-border pt-7">
              {[
                { value: "PyMuPDF", label: "PDF text extraction" },
                { value: "PG 18", label: "Job & resume storage" },
                { value: "JWT", label: "User-scoped privacy" },
              ].map((item) => (
                <div key={item.label}>
                  <p className="font-mono text-lg font-semibold tracking-tight text-foreground sm:text-xl">
                    {item.value}
                  </p>
                  <p className="mt-0.5 text-xs text-muted-foreground">{item.label}</p>
                </div>
              ))}
            </div>
          </Reveal>
        </div>

        {/* Right column: Theme-adaptive Optical Aperture Stage + Prism */}
        <div className="order-1 lg:order-2">
          <Reveal immediate distance="md" delayMs={90}>
            <HeroOpticalStage />
          </Reveal>
        </div>
      </div>
    </section>
  );
}
