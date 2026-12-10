"use client";

import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  RefreshCw,
  Server,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useBackendHealth } from "@/hooks/use-backend-health";
import { getApiBaseUrl } from "@/lib/env";

export function BackendHealthPanel() {
  const { status, data, error, lastCheckedAt, refresh } = useBackendHealth();
  const baseUrl = getApiBaseUrl();

  const dbConnected =
    status === "connected" && data !== null && data.database === "connected";
  const dbDegraded =
    status === "connected" && data !== null && data.database !== "connected";

  return (
    <Card className="surface-optical rounded-2xl border-border-strong/75 bg-card shadow-none">
      <CardHeader className="flex flex-col gap-4 border-b border-border/75 pb-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <CardTitle className="flex items-center gap-2 font-heading text-base tracking-tight">
            <Server className="size-4 text-primary" />
            FastAPI &amp; PostgreSQL Diagnostics
          </CardTitle>
          <CardDescription>
            Probing{" "}
            <code className="rounded border border-border bg-surface-2 px-1.5 py-0.5 font-mono text-[11px] text-foreground">
              {baseUrl}/api/health
            </code>
          </CardDescription>
        </div>

        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => void refresh()}
          disabled={status === "loading"}
          className="gap-1.5 self-start border-border-strong bg-surface-2 hover:bg-surface-3"
        >
          <RefreshCw
            className={status === "loading" ? "size-3.5 animate-spin" : "size-3.5"}
          />
          Test Connection
        </Button>
      </CardHeader>

      <CardContent className="space-y-4 pt-4">
        {status === "loading" && (
          <div
            aria-busy="true"
            className="flex items-center gap-2.5 rounded-xl border border-border bg-surface-2 p-3.5 text-sm text-muted-foreground"
          >
            <Loader2 className="size-4 animate-spin text-primary" />
            Contacting FastAPI health endpoint...
          </div>
        )}

        {status === "connected" && data && (
          <div className="space-y-3">
            {dbConnected ? (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-3.5 py-2.5">
                <div className="flex items-center gap-2 text-sm font-medium text-emerald-700 dark:text-emerald-300">
                  <CheckCircle2 className="size-4 shrink-0" />
                  Connected to {data.service}
                </div>
                <Badge
                  variant="outline"
                  className="border-emerald-500/40 bg-background/50 font-mono text-[11px] text-emerald-700 dark:text-emerald-300"
                >
                  v{data.version} · {data.environment}
                </Badge>
              </div>
            ) : (
              dbDegraded && (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3.5 py-2.5">
                  <div className="flex items-center gap-2 text-sm font-medium text-amber-700 dark:text-amber-300">
                    <AlertTriangle className="size-4 shrink-0" />
                    FastAPI reachable — database reported: {data.database}
                  </div>
                  <Badge
                    variant="outline"
                    className="border-amber-500/45 bg-background/50 font-mono text-[11px] text-amber-700 dark:text-amber-300"
                  >
                    v{data.version} · {data.environment}
                  </Badge>
                </div>
              )
            )}

            <div className="grid gap-3 text-xs sm:grid-cols-3">
              <div className="rounded-xl border border-border bg-surface-2 p-3">
                <p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                  Database Status
                </p>
                <p className="mt-1.5 font-mono font-medium tabular-nums text-foreground">
                  {data.database}
                </p>
              </div>
              <div className="rounded-xl border border-border bg-surface-2 p-3">
                <p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                  Server Timestamp (UTC)
                </p>
                <p
                  title={data.timestamp}
                  className="mt-1.5 truncate font-mono font-medium tabular-nums text-foreground"
                >
                  {data.timestamp}
                </p>
              </div>
              <div className="rounded-xl border border-border bg-surface-2 p-3">
                <p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                  Last Checked
                </p>
                <p className="mt-1.5 font-mono font-medium tabular-nums text-foreground">
                  {lastCheckedAt ?? "Just now"}
                </p>
              </div>
            </div>
          </div>
        )}

        {status === "disconnected" && (
          <div className="rounded-xl border border-destructive/40 bg-destructive/10 p-3.5 text-sm text-destructive">
            <div className="flex items-start gap-2.5">
              <AlertCircle className="mt-0.5 size-4 shrink-0" />
              <div className="space-y-1">
                <p className="font-medium">Disconnected from FastAPI backend</p>
                <p className="text-xs opacity-90">
                  {error ?? "Could not reach /api/health."} Ensure Uvicorn is running on
                  port 8000 and click Test Connection.
                </p>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
