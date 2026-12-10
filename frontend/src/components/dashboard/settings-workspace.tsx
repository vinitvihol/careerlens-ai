"use client";

import Link from "next/link";
import {
  ArrowRight,
  Check,
  Cpu,
  LogOut,
  Monitor,
  Moon,
  ShieldCheck,
  Sun,
  User,
} from "lucide-react";

import { BackendHealthPanel } from "@/components/dashboard/backend-health-panel";
import { OpticalAperture } from "@/components/motion";
import { useTheme } from "@/components/theme-provider";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/hooks/use-auth";
import { useBackendHealth } from "@/hooks/use-backend-health";
import { getApiBaseUrl } from "@/lib/env";
import { cn } from "cn";

function formatAccountDate(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

function getUserInitials(name: string | null | undefined, email: string): string {
  const source = name?.trim() || email.split("@")[0] || "U";
  const parts = source.split(/[\s._-]+/).filter(Boolean);
  if (parts.length === 0) return "U";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
}

function ThemePreviewThumbnail({ polarity }: { polarity: "dark" | "light" }) {
  const isDark = polarity === "dark";
  return (
    <div
      aria-hidden="true"
      className={cn(
        "mt-3 overflow-hidden rounded-lg border p-2",
        isDark
          ? "border-slate-700/80 bg-[#05070d]"
          : "border-slate-300/90 bg-[#f7f8fa]"
      )}
    >
      <div className="flex gap-2">
        <div
          className={cn(
            "w-8 shrink-0 space-y-1.5 rounded p-1.5",
            isDark ? "bg-[#080b14]" : "border border-slate-200 bg-white"
          )}
        >
          <div className="h-1.5 w-full rounded bg-blue-500/80" />
          <div
            className={cn(
              "h-1 w-4/5 rounded",
              isDark ? "bg-slate-700" : "bg-slate-200"
            )}
          />
          <div
            className={cn(
              "h-1 w-3/5 rounded",
              isDark ? "bg-slate-700" : "bg-slate-200"
            )}
          />
        </div>
        <div className="flex-1 space-y-1.5">
          <div
            className={cn(
              "h-2.5 w-2/3 rounded",
              isDark ? "bg-[#0c111e]" : "border border-slate-200 bg-white"
            )}
          />
          <div className="grid grid-cols-2 gap-1.5">
            <div
              className={cn(
                "h-6 rounded",
                isDark ? "bg-[#12192b]" : "border border-slate-200 bg-white"
              )}
            />
            <div
              className={cn(
                "h-6 rounded",
                isDark ? "bg-[#12192b]" : "border border-slate-200 bg-white"
              )}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

export function SettingsWorkspace() {
  const { user, status: authStatus, sessionMessage, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const { status: healthStatus, data: healthData } = useBackendHealth();
  const apiBaseUrl = getApiBaseUrl();

  const runtimeSpecs = [
    { label: "Backend API Base", value: apiBaseUrl },
    {
      label: "Service Name",
      value: healthData?.service ?? (healthStatus === "loading" ? "Checking..." : "Unavailable"),
    },
    {
      label: "API Version",
      value: healthData ? `v${healthData.version}` : healthStatus === "loading" ? "Checking..." : "—",
    },
    {
      label: "Environment",
      value: healthData?.environment ?? (healthStatus === "loading" ? "Checking..." : "—"),
    },
    {
      label: "PostgreSQL Status",
      value: healthData?.database ?? (healthStatus === "loading" ? "Checking..." : "Disconnected"),
    },
    { label: "Session Transport", value: "JWT Bearer (sessionStorage)" },
  ];

  return (
    <div className="mx-auto max-w-7xl space-y-7">
      {/* Editorial Header */}
      <header className="space-y-2.5 border-b border-border/80 pb-6">
        <div className="flex flex-wrap items-center gap-2.5">
          <OpticalAperture size="sm" variant="ambient" className="size-5" />
          <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-primary">
            Workspace Configuration
          </span>
          <Badge
            variant="outline"
            className="border-border-strong bg-surface-2 font-mono text-[10px] uppercase tracking-wider text-muted-foreground"
          >
            Live Session &amp; Diagnostics
          </Badge>
        </div>

        <h1 className="font-heading text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
          Settings &amp; System
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
          Review your authenticated PostgreSQL account session, customize your Optical
          Precision appearance theme, and inspect FastAPI connectivity diagnostics.
        </p>
      </header>

      {/* Asymmetric Two-Column System Grid */}
      <div className="grid items-start gap-6 lg:grid-cols-12">
        {/* Left Column (7 cols): Account & Appearance */}
        <div className="space-y-6 lg:col-span-7">
          {/* 01 · Account & Session */}
          <Card className="surface-optical rounded-2xl border-border-strong/75 bg-card shadow-none">
            <CardHeader className="flex flex-col gap-4 border-b border-border/75 pb-4 sm:flex-row sm:items-start sm:justify-between">
              <div className="space-y-1">
                <CardTitle className="flex items-center gap-2 font-heading text-base tracking-tight">
                  <User className="size-4 text-primary" />
                  01 · Account &amp; Session
                </CardTitle>
                <CardDescription>
                  Live account profile validated against{" "}
                  <code className="whitespace-nowrap rounded border border-border bg-surface-2 px-1.5 py-0.5 font-mono text-[11px] text-foreground">
                    GET /api/auth/me
                  </code>
                </CardDescription>
              </div>

              {authStatus === "authenticated" && user && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => logout("You have signed out of CareerLens AI.")}
                  className="gap-1.5 self-start border-border-strong bg-surface-2 hover:border-destructive/40 hover:bg-destructive/10 hover:text-destructive"
                >
                  <LogOut className="size-3.5" />
                  Sign Out
                </Button>
              )}
            </CardHeader>

            <CardContent className="space-y-4 pt-4">
              {authStatus === "checking" && (
                <div className="space-y-2.5 py-1" aria-busy="true">
                  <div className="optical-shimmer h-12 rounded-xl bg-surface-2" />
                  <div className="optical-shimmer h-16 rounded-xl bg-surface-2" />
                </div>
              )}

              {authStatus === "authenticated" && user && (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-3">
                    <div className="flex items-center gap-3">
                      <span className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-emerald-500/40 bg-background/60 font-heading text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                        {getUserInitials(user.full_name, user.email)}
                      </span>
                      <div>
                        <p className="flex items-center gap-1.5 text-sm font-medium text-emerald-700 dark:text-emerald-300">
                          <ShieldCheck className="size-4 shrink-0" />
                          Authenticated session active
                        </p>
                        <p className="font-mono text-[11px] text-emerald-800/80 dark:text-emerald-200/80">
                          {user.email}
                        </p>
                      </div>
                    </div>
                    <Badge
                      variant="outline"
                      className="border-emerald-500/40 bg-background/50 font-mono text-[11px] text-emerald-700 dark:text-emerald-300"
                    >
                      {user.is_active ? "Active Account" : "Inactive"}
                    </Badge>
                  </div>

                  <div className="grid gap-3 text-xs sm:grid-cols-2">
                    <div className="rounded-xl border border-border bg-surface-2 p-3.5">
                      <p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                        Full Name
                      </p>
                      <p className="mt-1.5 font-medium text-foreground">
                        {user.full_name?.trim() || "Not provided"}
                      </p>
                    </div>

                    <div className="rounded-xl border border-border bg-surface-2 p-3.5">
                      <p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                        Member Since
                      </p>
                      <p className="mt-1.5 font-mono font-medium tabular-nums text-foreground">
                        {formatAccountDate(user.created_at)}
                      </p>
                    </div>

                    <div className="rounded-xl border border-border bg-surface-2 p-3.5 sm:col-span-2">
                      <p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                        PostgreSQL User UUID
                      </p>
                      <p
                        title={user.id}
                        className="mt-1.5 truncate font-mono font-medium tabular-nums text-foreground"
                      >
                        {user.id}
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {authStatus === "unauthenticated" && (
                <div className="flex flex-col items-start justify-between gap-4 rounded-xl border border-border-strong bg-surface-2/80 p-4 sm:flex-row sm:items-center">
                  <div className="space-y-1">
                    <p className="font-heading text-sm font-semibold text-foreground">
                      No active user session
                    </p>
                    <p className="text-xs leading-relaxed text-muted-foreground">
                      {sessionMessage ??
                        "Sign in or register inside Resume Analyzer to store personal PDF resumes and view your profile here."}
                    </p>
                  </div>
                  <Link
                    href="/dashboard/resume-analyzer"
                    className={cn(
                      buttonVariants({ variant: "default", size: "sm" }),
                      "optical-interactive shrink-0 gap-1.5"
                    )}
                  >
                    Sign In / Register
                    <ArrowRight className="size-3.5" />
                  </Link>
                </div>
              )}

              <p className="text-xs text-muted-foreground">
                JWT access tokens are stored in browser{" "}
                <code className="font-mono text-[11px]">sessionStorage</code> for local
                development; HttpOnly cookie migration is planned for production hardening.
              </p>
            </CardContent>
          </Card>

          {/* 02 · Appearance with Live Miniature Previews */}
          <Card className="surface-optical rounded-2xl border-border-strong/75 bg-card shadow-none">
            <CardHeader className="border-b border-border/75 pb-4">
              <CardTitle className="flex items-center gap-2 font-heading text-base tracking-tight">
                <Monitor className="size-4 text-primary" />
                02 · Appearance
              </CardTitle>
              <CardDescription>
                Select your Optical Precision workspace polarity. Changes persist locally.
              </CardDescription>
            </CardHeader>

            <CardContent className="pt-4">
              <div className="grid gap-3.5 sm:grid-cols-2">
                <button
                  type="button"
                  aria-pressed={theme === "dark"}
                  onClick={() => setTheme("dark")}
                  className={cn(
                    "optical-interactive flex flex-col justify-between rounded-xl border p-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60",
                    theme === "dark"
                      ? "border-primary bg-primary/[0.08]"
                      : "border-border bg-surface-2/75 hover:border-border-strong hover:bg-surface-3/70"
                  )}
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <div className="flex size-8 shrink-0 items-center justify-center rounded-lg border border-border-strong bg-background text-primary">
                          <Moon className="size-4" />
                        </div>
                        <p className="font-heading text-sm font-semibold text-foreground">
                          Obsidian Precision
                        </p>
                      </div>
                      {theme === "dark" && (
                        <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
                          <Check className="size-3" />
                        </span>
                      )}
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                      Deep midnight navy surfaces calibrated for extended document review.
                    </p>
                  </div>
                  <ThemePreviewThumbnail polarity="dark" />
                </button>

                <button
                  type="button"
                  aria-pressed={theme === "light"}
                  onClick={() => setTheme("light")}
                  className={cn(
                    "optical-interactive flex flex-col justify-between rounded-xl border p-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60",
                    theme === "light"
                      ? "border-primary bg-primary/[0.08]"
                      : "border-border bg-surface-2/75 hover:border-border-strong hover:bg-surface-3/70"
                  )}
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <div className="flex size-8 shrink-0 items-center justify-center rounded-lg border border-border-strong bg-background text-primary">
                          <Sun className="size-4" />
                        </div>
                        <p className="font-heading text-sm font-semibold text-foreground">
                          Editorial Ivory
                        </p>
                      </div>
                      {theme === "light" && (
                        <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
                          <Check className="size-3" />
                        </span>
                      )}
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                      High-contrast ivory paper surfaces with crisp architectural hairlines.
                    </p>
                  </div>
                  <ThemePreviewThumbnail polarity="light" />
                </button>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Right Column (5 cols): Live Backend Health & System Specs */}
        <div className="space-y-6 lg:col-span-5">
          <BackendHealthPanel />

          <Card className="surface-optical rounded-2xl border-border-strong/75 bg-card shadow-none">
            <CardHeader className="border-b border-border/75 pb-4">
              <CardTitle className="flex items-center gap-2 font-heading text-base tracking-tight">
                <Cpu className="size-4 text-[var(--brand-cyan)]" />
                04 · System Specification
              </CardTitle>
              <CardDescription>
                Factual runtime properties reported by client &amp;{" "}
                <code className="font-mono text-[11px]">/api/health</code>.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              <dl className="divide-y divide-border/75">
                {runtimeSpecs.map((spec) => (
                  <div
                    key={spec.label}
                    className="flex items-center justify-between gap-4 px-5 py-3 text-xs"
                  >
                    <dt className="text-muted-foreground">{spec.label}</dt>
                    <dd className="truncate font-mono font-medium text-foreground">
                      {spec.value}
                    </dd>
                  </div>
                ))}
              </dl>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
