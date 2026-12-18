"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Briefcase,
  ChevronRight,
  Compass,
  FileSearch,
  GitCompareArrows,
  Home,
  LayoutDashboard,
  Layers,
  Lock,
  Menu,
  Settings,
  UserCheck,
  X,
} from "lucide-react";

import { ApiStatusBadge } from "@/components/layout/api-status-badge";
import { BrandLogo } from "@/components/layout/brand-logo";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { PageTransition } from "@/components/motion";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/hooks/use-auth";
import { cn } from "cn";

export interface DashboardNavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: "Live" | "Planned";
  group: "core" | "upcoming" | "system";
}

const NAV_ITEMS: DashboardNavItem[] = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard, group: "core" },
  {
    href: "/dashboard/resume-analyzer",
    label: "Resume Analyzer",
    icon: FileSearch,
    badge: "Live",
    group: "core",
  },
  {
    href: "/dashboard/job-discovery",
    label: "Job Discovery",
    icon: Compass,
    badge: "Live",
    group: "core",
  },
  {
    href: "/dashboard/job-matching",
    label: "Job Matching",
    icon: GitCompareArrows,
    badge: "Live",
    group: "core",
  },
  {
    href: "/dashboard/skill-gap-analysis",
    label: "Skill Gap Analysis",
    icon: Layers,
    badge: "Planned",
    group: "upcoming",
  },
  {
    href: "/dashboard/applications",
    label: "Applications",
    icon: Briefcase,
    badge: "Planned",
    group: "upcoming",
  },
  {
    href: "/dashboard/analytics",
    label: "Analytics",
    icon: BarChart3,
    badge: "Planned",
    group: "upcoming",
  },
  { href: "/dashboard/settings", label: "Settings", icon: Settings, group: "system" },
];

const NAV_GROUPS: Array<{ key: DashboardNavItem["group"]; label: string }> = [
  { key: "core", label: "Workspace" },
  { key: "upcoming", label: "Intelligence Roadmap" },
  { key: "system", label: "System" },
];

function getCurrentPageTitle(pathname: string): string {
  const match = NAV_ITEMS.find((item) => item.href === pathname);
  return match?.label ?? "Dashboard";
}

function getRouteStatusMeta(pathname: string): {
  label: string;
  className: string;
} {
  if (
    pathname === "/dashboard/job-discovery" ||
    pathname === "/dashboard/resume-analyzer"
  ) {
    return {
      label: "Live PostgreSQL API",
      className: "border-primary/35 bg-primary/10 text-primary",
    };
  }
  if (pathname === "/dashboard/job-matching") {
    return {
      label: "Live Hybrid Engine",
      className: "border-primary/35 bg-primary/10 text-primary",
    };
  }
  if (pathname === "/dashboard/settings") {
    return {
      label: "Live API Health",
      className:
        "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
    };
  }
  if (pathname === "/dashboard") {
    return {
      label: "Live Workspace",
      className: "border-primary/35 bg-primary/10 text-primary",
    };
  }
  return {
    label: "Planned Milestone",
    className: "border-border-strong bg-surface-2 text-muted-foreground",
  };
}

function SidebarNav({
  pathname,
  onNavigate,
}: {
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4" aria-label="Dashboard">
      {NAV_GROUPS.map((group) => {
        const items = NAV_ITEMS.filter((item) => item.group === group.key);
        return (
          <div key={group.key} className="space-y-1">
            <p className="px-3 pb-1 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground/80">
              {group.label}
            </p>
            {items.map((item) => {
              const Icon = item.icon;
              const isActive = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={onNavigate}
                  aria-current={isActive ? "page" : undefined}
                  className={cn(
                    "relative flex items-center justify-between gap-2 rounded-lg px-3 py-2 text-[13px] font-medium transition-[background-color,color,border-color] duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60",
                    isActive
                      ? "bg-surface-2 text-foreground"
                      : "text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
                  )}
                >
                  {isActive && (
                    <span
                      aria-hidden="true"
                      className="optical-rail-active absolute inset-y-1.5 left-0 w-[2px] rounded-full bg-primary"
                    />
                  )}
                  <span className="flex min-w-0 items-center gap-2.5">
                    <Icon
                      className={cn(
                        "size-4 shrink-0 transition-colors duration-150",
                        isActive ? "text-primary" : "text-muted-foreground"
                      )}
                    />
                    <span className="truncate">{item.label}</span>
                  </span>
                  {item.badge && (
                    <span
                      className={cn(
                        "shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-medium",
                        item.badge === "Live"
                          ? "border border-primary/30 bg-primary/10 text-primary"
                          : "bg-surface-2 text-muted-foreground"
                      )}
                    >
                      {item.badge}
                    </span>
                  )}
                </Link>
              );
            })}
          </div>
        );
      })}
    </nav>
  );
}

function SidebarFooter({ onNavigate }: { onNavigate?: () => void }) {
  const { status, user } = useAuth();

  return (
    <div className="space-y-2.5 border-t border-sidebar-border p-3.5">
      {status === "authenticated" && user ? (
        <div className="flex items-center gap-2.5 rounded-lg border border-border bg-surface-2 px-3 py-2">
          <UserCheck className="size-4 shrink-0 text-[var(--brand-cyan)]" />
          <div className="min-w-0">
            <p className="truncate text-xs font-medium text-foreground">
              {user.full_name || user.email}
            </p>
            <p className="truncate text-[10px] text-muted-foreground">
              {user.email}
            </p>
          </div>
        </div>
      ) : (
        <Link
          href="/dashboard/resume-analyzer"
          onClick={onNavigate}
          className="flex items-center gap-2.5 rounded-lg border border-border bg-surface-2 px-3 py-2 text-xs text-muted-foreground transition-colors hover:border-border-strong hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
        >
          <Lock className="size-3.5 shrink-0 text-primary" />
          <span className="truncate">Sign in for private resumes</span>
        </Link>
      )}

      <Link
        href="/"
        onClick={onNavigate}
        className="flex items-center gap-2 rounded-md px-2.5 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-sidebar-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
      >
        <Home className="size-3.5" />
        <span>Back to Landing Page</span>
      </Link>
    </div>
  );
}

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const currentTitle = getCurrentPageTitle(pathname);
  const statusMeta = getRouteStatusMeta(pathname);

  useEffect(() => {
    if (!mobileOpen) return;

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobileOpen(false);
      }
    };

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", handleKeyDown);

    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [mobileOpen]);

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:text-primary-foreground"
      >
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside className="hidden w-[248px] shrink-0 flex-col border-r border-sidebar-border bg-sidebar lg:flex">
        <div className="flex h-14 items-center border-b border-sidebar-border px-4">
          <BrandLogo href="/dashboard" />
        </div>

        <SidebarNav pathname={pathname} />
        <SidebarFooter />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Workspace navigation"
          className="fixed inset-0 z-50 flex lg:hidden"
        >
          <div
            className="optical-drawer-backdrop fixed inset-0 bg-black/65 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="optical-drawer-panel relative z-10 flex w-72 max-w-[85vw] flex-col border-r border-sidebar-border bg-sidebar">
            <div className="flex h-14 items-center justify-between border-b border-sidebar-border px-4">
              <BrandLogo href="/dashboard" />
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close sidebar"
                className="inline-flex size-8 items-center justify-center rounded-md border border-border text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
              >
                <X className="size-4" />
              </button>
            </div>
            <SidebarNav pathname={pathname} onNavigate={() => setMobileOpen(false)} />
            <SidebarFooter onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Minimal Architectural Top Bar */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-4 border-b border-border bg-background/85 px-4 backdrop-blur-md sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open sidebar navigation"
              aria-expanded={mobileOpen}
              className="inline-flex size-9 items-center justify-center rounded-lg border border-border-strong bg-surface-2 text-foreground transition-colors hover:bg-surface-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 lg:hidden"
            >
              <Menu className="size-4" />
            </button>

            <nav
              aria-label="Breadcrumb"
              className="flex min-w-0 items-center gap-1.5 text-sm"
            >
              <Link
                href="/dashboard"
                className="hidden text-muted-foreground transition-colors hover:text-foreground sm:inline"
              >
                Workspace
              </Link>
              <ChevronRight
                className="hidden size-3.5 text-muted-foreground/60 sm:inline"
                aria-hidden="true"
              />
              <span className="truncate font-heading font-semibold text-foreground">
                {currentTitle}
              </span>
            </nav>

            <Badge
              variant="outline"
              className={cn("hidden sm:inline-flex", statusMeta.className)}
            >
              {statusMeta.label}
            </Badge>
          </div>

          <div className="flex items-center gap-2">
            <ApiStatusBadge showDetails />
            <ThemeToggle />
          </div>
        </header>

        {/* Page Content */}
        <main id="main-content" className="flex-1 p-4 sm:p-6 lg:p-8">
          <PageTransition routeKey={pathname}>{children}</PageTransition>
        </main>
      </div>
    </div>
  );
}
