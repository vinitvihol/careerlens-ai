import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { HeroTelemetryCards } from "@/components/landing/hero-telemetry";
import { PrismArtwork } from "@/components/landing/prism-artwork";

export function HeroSection() {
  return (
    <section className="relative min-h-screen overflow-hidden bg-[#050811] pt-14">
      {/* Editorial dot-grid background */}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          backgroundImage: `radial-gradient(rgba(59,130,246,0.09) 1px, transparent 1px)`,
          backgroundSize: "40px 40px",
        }}
      />
      {/* Atmospheric bloom */}
      <div className="pointer-events-none absolute left-1/4 top-1/3 h-[600px] w-[600px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#1e3a5f]/12 blur-[120px]" />
      <div className="pointer-events-none absolute right-1/4 top-1/4 h-[300px] w-[300px] rounded-full bg-[#1e1b4b]/10 blur-[80px]" />

      <div className="relative mx-auto grid min-h-[calc(100vh-56px)] max-w-6xl grid-cols-1 items-center gap-12 px-5 py-20 sm:px-6 lg:grid-cols-2 lg:py-0">

        {/* ── Left column: Editorial copy ── */}
        <div className="order-2 max-w-[540px] lg:order-1">
          {/* Overline label */}
          <p className="text-label mb-8 text-xs text-[#3b82f6]">Career Intelligence Platform</p>

          {/* Display headline */}
          <h1 className="text-display text-[#f1f5f9]">
            Your career.{" "}
            <span className="block text-[#3b82f6]">Seen</span>
            <span className="block">differently.</span>
          </h1>

          {/* Editorial subtext */}
          <p className="mt-7 max-w-sm text-[1.0625rem] leading-relaxed text-[#64748b]">
            CareerLens AI extracts signal from your resume, finds the roles that
            fit, and shows exactly where your profile needs strengthening.
          </p>

          {/* CTAs */}
          <div className="mt-10 flex flex-wrap items-center gap-4">
            <Link
              href="/dashboard"
              className="inline-flex h-11 items-center gap-2.5 rounded-md bg-[#3b82f6] px-6 text-[0.9375rem] font-semibold text-white transition-all hover:bg-[#2563eb] hover:gap-3"
            >
              Get started
              <ArrowRight className="size-4" />
            </Link>
            <a
              href="#product-demo"
              className="inline-flex h-11 items-center gap-2 rounded-md border border-white/[0.1] px-6 text-[0.9375rem] font-medium text-[#94a3b8] transition-colors hover:border-white/[0.2] hover:text-[#e2e8f0]"
            >
              Explore product
            </a>
          </div>

          {/* Editorial fact strip */}
          <div className="mt-14 flex items-start gap-8 border-t border-white/[0.06] pt-7">
            {[
              { value: "4", label: "AI/ML modules" },
              { value: "11", label: "Platform modules" },
              { value: "100%", label: "Open source" },
            ].map((item) => (
              <div key={item.label}>
                <p className="font-mono text-xl font-semibold tracking-tight text-[#e2e8f0]">{item.value}</p>
                <p className="mt-0.5 text-[11px] text-[#475569]">{item.label}</p>
              </div>
            ))}
          </div>
        </div>

        {/* ── Right column: Prism artwork + telemetry overlay ── */}
        <div className="order-1 relative lg:order-2">
          {/* Telemetry cards floating over the prism */}
          <div className="relative mx-auto max-w-[520px]">
            <HeroTelemetryCards />
            <PrismArtwork className="w-full" />
          </div>
        </div>
      </div>

      {/* Bottom fade to next section */}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-32 bg-gradient-to-t from-[#050811] to-transparent" />
    </section>
  );
}
