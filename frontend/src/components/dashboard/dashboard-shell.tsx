"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Briefcase,
  Compass,
  FileSearch,
  GitCompareArrows,
  Home,
  LayoutDashboard,
  Layers,
  Menu,
  Settings,
  X,
} from "lucide-react";

import { ApiStatusBadge } from "@/components/layout/api-status-badge";
import { BrandLogo } from "@/components/layout/brand-logo";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { cn } from "cn";

export interface DashboardNavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}

const NAV_ITEMS: DashboardNavItem[] = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  {
    href: "/dashboard/resume-analyzer",
    label: "Resume Analyzer",
    icon: FileSearch,
    badge: "Live",
  },
  {
    href: "/dashboard/job-discovery",
    label: "Job Discovery",
    icon: Compass,
    badge: "Live",
  },
  {
    href: "/dashboard/job-matching",
    label: "Job Matching",
    icon: GitCompareArrows,
    badge: "Planned",
  },
  {
    href: "/dashboard/skill-gap-analysis",
    label: "Skill Gap Analysis",
    icon: Layers,
    badge: "Planned",
  },
  {
    href: "/dashboard/applications",
    label: "Applications",
    icon: Briefcase,
    badge: "Planned",
  },
  {
    href: "/dashboard/analytics",
    label: "Analytics",
    icon: BarChart3,
    badge: "Planned",
  },
  { href: "/dashboard/settings", label: "Settings", icon: Settings },
];

function getCurrentPageTitle(pathname: string): string {
  const match = NAV_ITEMS.find((item) => item.href === pathname);
  return match?.label ?? "Dashboard";
}

function SidebarNav({
  pathname,
  onNavigate,
}: {
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <nav className="flex-1 space-y-1 px-3 py-4" aria-label="Dashboard">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        const isActive = pathname === item.href;
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            className={cn(
              "flex items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
              isActive
                ? "bg-primary/12 text-primary border border-primary/25"
                : "text-sidebar-foreground/80 hover:bg-sidebar-accent hover:text-sidebar-accent-foreground border border-transparent"
            )}
          >
            <span className="flex items-center gap-2.5 truncate">
              <Icon className="size-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </span>
            {item.badge && (
              <span
                className={cn(
                  "rounded px-1.5 py-0.5 text-[10px] font-medium",
                  item.badge === "Live"
                    ? "bg-primary/15 text-primary"
                    : "bg-muted text-muted-foreground"
                )}
              >
                {item.badge}
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );
}

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const currentTitle = getCurrentPageTitle(pathname);

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-sidebar-border bg-sidebar lg:flex">
        <div className="flex h-16 items-center border-b border-sidebar-border px-5">
          <BrandLogo href="/dashboard" />
        </div>

        <SidebarNav pathname={pathname} />

        <div className="border-t border-sidebar-border p-4 space-y-3">
          <div className="rounded-lg border border-border bg-card/60 p-3">
            <p className="text-xs font-medium text-foreground">Demo Workspace</p>
            <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
              UI foundation uses static sample data. Auth and PostgreSQL are deferred.
            </p>
          </div>
          <Link
            href="/"
            className="flex items-center gap-2 rounded-md px-2 py-1.5 text-xs font-medium text-muted-foreground hover:bg-sidebar-accent hover:text-foreground"
          >
            <Home className="size-3.5" />
            Back to Landing Page
          </Link>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col border-r border-sidebar-border bg-sidebar">
            <div className="flex h-16 items-center justify-between border-b border-sidebar-border px-4">
              <BrandLogo href="/dashboard" />
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close sidebar"
                className="inline-flex size-8 items-center justify-center rounded-md border border-border text-muted-foreground hover:text-foreground"
              >
                <X className="size-4" />
              </button>
            </div>
            <SidebarNav pathname={pathname} onNavigate={() => setMobileOpen(false)} />
            <div className="border-t border-sidebar-border p-4">
              <Link
                href="/"
                onClick={() => setMobileOpen(false)}
                className="flex items-center gap-2 rounded-md px-2 py-1.5 text-xs font-medium text-muted-foreground hover:bg-sidebar-accent hover:text-foreground"
              >
                <Home className="size-3.5" />
                Back to Landing Page
              </Link>
            </div>
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-border bg-background/85 px-4 backdrop-blur-md sm:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open sidebar navigation"
              className="inline-flex size-9 items-center justify-center rounded-lg border border-border bg-card text-foreground lg:hidden"
            >
              <Menu className="size-4" />
            </button>
            <div className="flex items-center gap-2.5 min-w-0">
              <h1 className="truncate text-base font-semibold text-foreground sm:text-lg">
                {currentTitle}
              </h1>
              {pathname === "/dashboard/job-discovery" ||
              pathname === "/dashboard/resume-analyzer" ? (
                <Badge
                  variant="outline"
                  className="hidden border-primary/35 bg-primary/10 text-primary sm:inline-flex"
                >
                  Live PostgreSQL API
                </Badge>
              ) : (
                <Badge
                  variant="outline"
                  className="hidden border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300 sm:inline-flex"
                >
                  Demo Preview Data
                </Badge>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <ApiStatusBadge showDetails />
            <ThemeToggle />
          </div>
        </header>

        {/* Page Content */}
        <main className="flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
