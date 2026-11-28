"use client";

import { useState } from "react";
import Link from "next/link";

import { Menu, X } from "lucide-react";

import { ApiStatusBadge } from "@/components/layout/api-status-badge";
import { BrandLogo } from "@/components/layout/brand-logo";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const NAV_LINKS = [
  { href: "#product-demo", label: "Product" },
  { href: "#intelligence", label: "Intelligence" },
  { href: "#workflow", label: "Workflow" },
];

export function LandingNavbar() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [authNotice, setAuthNotice] = useState(false);

  return (
    <header className="fixed inset-x-0 top-0 z-50">
      {/* Thin top rule */}
      <div className="h-px w-full bg-gradient-to-r from-transparent via-[#3b82f6]/30 to-transparent" />

      <div className="border-b border-white/[0.06] bg-[#050811]/80 backdrop-blur-xl">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-5 sm:px-6">
          <BrandLogo />

          {/* Desktop nav */}
          <nav className="hidden items-center gap-7 md:flex" aria-label="Primary navigation">
            {NAV_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="text-[13px] font-medium text-[#64748b] transition-colors hover:text-[#e2e8f0]"
              >
                {link.label}
              </a>
            ))}
          </nav>

          {/* Desktop actions */}
          <div className="hidden items-center gap-2 md:flex">
            <ApiStatusBadge />
            <ThemeToggle />
            <button
              type="button"
              onClick={() => setAuthNotice((v) => !v)}
              className="text-[13px] font-medium text-[#64748b] transition-colors hover:text-[#e2e8f0] px-3 py-1.5"
            >
              Sign in
            </button>
            <Link
              href="/dashboard"
              className="inline-flex h-8 items-center gap-1.5 rounded-md bg-[#3b82f6] px-4 text-[13px] font-semibold text-white transition-colors hover:bg-[#2563eb]"
            >
              Get started
            </Link>
          </div>

          {/* Mobile controls */}
          <div className="flex items-center gap-2 md:hidden">
            <ThemeToggle />
            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label={mobileOpen ? "Close menu" : "Open menu"}
              className="inline-flex size-9 items-center justify-center rounded-md border border-white/[0.1] text-[#94a3b8]"
            >
              {mobileOpen ? <X className="size-4" /> : <Menu className="size-4" />}
            </button>
          </div>
        </div>
      </div>

      {/* Auth notice banner */}
      {authNotice && (
        <div className="border-b border-white/[0.06] bg-[#0b1120]/95 px-5 py-3 text-xs text-[#64748b]">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
            <span>
              Authentication is planned for a future milestone. Explore the workspace using sample demonstration data now.
            </span>
            <div className="flex items-center gap-4">
              <Link href="/dashboard" className="font-medium text-[#3b82f6] hover:underline">
                Open dashboard preview
              </Link>
              <button onClick={() => setAuthNotice(false)} className="hover:text-[#e2e8f0]">Dismiss</button>
            </div>
          </div>
        </div>
      )}

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="border-b border-white/[0.06] bg-[#050811]/98 px-5 py-4 md:hidden">
          <div className="flex flex-col gap-1">
            {NAV_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-md px-3 py-2.5 text-sm text-[#64748b] hover:bg-white/[0.04] hover:text-[#e2e8f0]"
              >
                {link.label}
              </a>
            ))}
            <div className="mt-3 flex flex-col gap-2">
              <button
                type="button"
                onClick={() => { setAuthNotice(true); setMobileOpen(false); }}
                className={cn(buttonVariants({ variant: "outline" }), "w-full text-sm")}
              >
                Sign in (Planned)
              </button>
              <Link
                href="/dashboard"
                onClick={() => setMobileOpen(false)}
                className="flex h-10 w-full items-center justify-center rounded-md bg-[#3b82f6] text-sm font-semibold text-white"
              >
                Get started
              </Link>
            </div>
            <div className="mt-3 pt-3 border-t border-white/[0.06]">
              <ApiStatusBadge showDetails />
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
