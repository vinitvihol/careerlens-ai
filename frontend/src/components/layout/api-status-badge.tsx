"use client";

import { RefreshCw } from "lucide-react";

import { useBackendHealth } from "@/hooks/use-backend-health";
import { cn } from "cn";

interface ApiStatusBadgeProps {
  showDetails?: boolean;
  className?: string;
}

export function ApiStatusBadge({
  showDetails = false,
  className,
}: ApiStatusBadgeProps) {
  const { status, data, error, lastCheckedAt, refresh } = useBackendHealth();

  const statusConfig = {
    loading: {
      label: "Checking API",
      dotClass: "bg-amber-400 animate-pulse",
      pillClass:
        "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300",
    },
    connected: {
      label: "Connected",
      dotClass: "bg-emerald-500",
      pillClass:
        "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
    },
    disconnected: {
      label: "Disconnected",
      dotClass: "bg-rose-500",
      pillClass:
        "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300",
    },
  }[status];

  return (
    <div className={cn("inline-flex items-center gap-1.5", className)}>
      <div
        className={cn(
          "inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-xs font-medium",
          statusConfig.pillClass
        )}
        title={
          status === "connected" && data
            ? `${data.service} v${data.version} (${data.environment})`
            : error ?? "Checking FastAPI backend health endpoint"
        }
      >
        <span className={cn("size-1.5 rounded-full", statusConfig.dotClass)} />
        <span>API: {statusConfig.label}</span>
        {showDetails && status === "connected" && data && (
          <span className="hidden font-mono text-[11px] opacity-80 sm:inline">
            · v{data.version}
          </span>
        )}
        {showDetails && lastCheckedAt && (
          <span className="hidden text-[11px] opacity-75 md:inline">
            ({lastCheckedAt})
          </span>
        )}
      </div>

      <button
        type="button"
        onClick={() => void refresh()}
        disabled={status === "loading"}
        aria-label="Refresh backend API status"
        title="Re-check FastAPI /api/health"
        className="inline-flex size-7 items-center justify-center rounded-md border border-border-strong bg-surface-2 text-muted-foreground transition-colors hover:bg-surface-3 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 disabled:opacity-50"
      >
        <RefreshCw
          className={cn("size-3.5", status === "loading" && "animate-spin")}
        />
      </button>
    </div>
  );
}
