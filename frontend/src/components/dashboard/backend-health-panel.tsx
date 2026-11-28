"use client";

import { AlertCircle, CheckCircle2, Loader2, RefreshCw, Server } from "lucide-react";

import { useBackendHealth } from "@/hooks/use-backend-health";
import { getApiBaseUrl } from "@/lib/env";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export function BackendHealthPanel() {
  const { status, data, error, lastCheckedAt, refresh } = useBackendHealth();
  const baseUrl = getApiBaseUrl();

  return (
    <Card className="border-border/80">
      <CardHeader className="flex flex-row items-start justify-between gap-4">
        <div className="space-y-1">
          <CardTitle className="flex items-center gap-2 text-base">
            <Server className="size-4 text-primary" />
            FastAPI Backend Connectivity
          </CardTitle>
          <CardDescription>
            Live status from{" "}
            <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs">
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
          className="gap-1.5"
        >
          <RefreshCw
            className={status === "loading" ? "size-3.5 animate-spin" : "size-3.5"}
          />
          Test Connection
        </Button>
      </CardHeader>

      <CardContent className="space-y-4">
        {status === "loading" && (
          <div className="flex items-center gap-2.5 rounded-lg border border-border bg-muted/40 p-3 text-sm text-muted-foreground">
            <Loader2 className="size-4 animate-spin text-primary" />
            Contacting FastAPI health endpoint...
          </div>
        )}

        {status === "connected" && data && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3">
              <div className="flex items-center gap-2 text-sm font-medium text-emerald-700 dark:text-emerald-300">
                <CheckCircle2 className="size-4" />
                Connected to {data.service}
              </div>
              <Badge variant="outline" className="border-emerald-500/40 text-emerald-700 dark:text-emerald-300">
                v{data.version} · {data.environment}
              </Badge>
            </div>

            <div className="grid gap-3 text-xs sm:grid-cols-3">
              <div className="rounded-md border border-border bg-background/60 p-3">
                <p className="text-muted-foreground">Database Status</p>
                <p className="mt-1 font-mono font-medium text-foreground">
                  {data.database}
                </p>
              </div>
              <div className="rounded-md border border-border bg-background/60 p-3">
                <p className="text-muted-foreground">Server Timestamp (UTC)</p>
                <p className="mt-1 font-mono font-medium text-foreground truncate">
                  {data.timestamp}
                </p>
              </div>
              <div className="rounded-md border border-border bg-background/60 p-3">
                <p className="text-muted-foreground">Last Checked</p>
                <p className="mt-1 font-mono font-medium text-foreground">
                  {lastCheckedAt ?? "Just now"}
                </p>
              </div>
            </div>
          </div>
        )}

        {status === "disconnected" && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3.5 text-sm text-rose-700 dark:text-rose-300">
            <div className="flex items-start gap-2.5">
              <AlertCircle className="mt-0.5 size-4 shrink-0" />
              <div className="space-y-1">
                <p className="font-medium">Disconnected from FastAPI backend</p>
                <p className="text-xs opacity-90">
                  {error ?? "Could not reach /api/health."} Start the backend server with
                  Uvicorn on port 8000 and click Test Connection.
                </p>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
