"use client";

import { useCallback, useEffect, useState } from "react";
import { LogOut, RefreshCw, UserCheck } from "lucide-react";

import { AnimatedNumber, OpticalAperture } from "@/components/motion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/hooks/use-auth";
import {
  ApiClientError,
  deleteResumeById,
  fetchResumes,
} from "@/lib/api-client";
import { cn } from "cn";
import type {
  ResumeDetailResponse,
  ResumeListResponse,
} from "@/types/resumes";
import { AuthGateCard } from "./auth-gate-card";
import { ResumeAnalysisView } from "./resume-analysis-view";
import { ResumeHistoryList } from "./resume-history-list";
import { ResumeUploadZone } from "./resume-upload-zone";

export function ResumeAnalyzerWorkspace() {
  const {
    token,
    user,
    status: authStatus,
    sessionMessage,
    login,
    register,
    logout,
    handleUnauthorized,
  } = useAuth();

  const [refreshNonce, setRefreshNonce] = useState(0);
  const [selectedResumeId, setSelectedResumeId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const [historyState, setHistoryState] = useState<{
    resolvedKey: string | null;
    data: ResumeListResponse | null;
    error: string | null;
  }>({
    resolvedKey: null,
    data: null,
    error: null,
  });

  const currentHistoryKey =
    authStatus === "authenticated" && token ? `${token}|${refreshNonce}` : null;

  useEffect(() => {
    if (!token || !currentHistoryKey) return;

    const controller = new AbortController();
    let active = true;
    const keyForCall = currentHistoryKey;

    fetchResumes(token, { signal: controller.signal })
      .then((data) => {
        if (!active) return;
        setHistoryState({
          resolvedKey: keyForCall,
          data,
          error: null,
        });
        setSelectedResumeId((prev) => {
          if (prev && data.items.some((item) => item.id === prev)) {
            return prev;
          }
          return data.items[0]?.id ?? null;
        });
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        if (err instanceof ApiClientError && err.statusCode === 401) {
          handleUnauthorized();
          return;
        }
        setHistoryState((prev) => ({
          resolvedKey: keyForCall,
          data: prev.data,
          error:
            err instanceof ApiClientError
              ? err.message
              : "Unable to load resume history.",
        }));
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [token, currentHistoryKey, handleUnauthorized]);

  const handleUploadComplete = useCallback((uploaded: ResumeDetailResponse) => {
    setDeleteError(null);
    setSelectedResumeId(uploaded.id);
    setRefreshNonce((n) => n + 1);
  }, []);

  const handleDeleteResume = useCallback(
    async (resumeId: string) => {
      if (!token) return;
      setDeletingId(resumeId);
      setDeleteError(null);
      try {
        await deleteResumeById(resumeId, token);
        setSelectedResumeId((prev) => (prev === resumeId ? null : prev));
        setRefreshNonce((n) => n + 1);
      } catch (err) {
        if (err instanceof ApiClientError && err.statusCode === 401) {
          handleUnauthorized();
          return;
        }
        setDeleteError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to delete resume."
        );
      } finally {
        setDeletingId(null);
      }
    },
    [token, handleUnauthorized]
  );

  const historyLoading =
    currentHistoryKey !== null && historyState.resolvedKey !== currentHistoryKey;
  const historyItems = historyState.data?.items ?? [];
  const historyTotal = historyState.data?.total ?? 0;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      {/* Editorial Workspace Header */}
      <header className="flex flex-col gap-5 border-b border-border/80 pb-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-[0.18em] text-primary">
              <span className="size-1.5 rounded-full bg-primary" />
              Document Intelligence
            </span>
            <Badge
              variant="outline"
              className="border-border-strong bg-surface-2 font-mono text-[10px] uppercase tracking-wider text-muted-foreground"
            >
              PyMuPDF · /api/resumes/*
            </Badge>
          </div>

          <h1 className="font-heading text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            Resume Analyzer
          </h1>

          <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
            Upload PDF resumes for multi-page PyMuPDF extraction, inspect candidate
            contact and skill coverage, and manage private resume history per account.
          </p>
        </div>

        {authStatus === "authenticated" && user && (
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center gap-2 rounded-lg border border-border-strong bg-surface-2 px-3 py-1.5 text-xs text-muted-foreground">
              <UserCheck className="size-3.5 text-[var(--brand-cyan)]" />
              <span className="max-w-[180px] truncate font-medium text-foreground">
                {user.full_name || user.email}
              </span>
              <span className="border-l border-border pl-2 font-mono text-[11px] text-muted-foreground">
                <AnimatedNumber value={historyTotal} /> saved
              </span>
            </div>

            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setRefreshNonce((n) => n + 1)}
              disabled={historyLoading}
              className="gap-1.5 border-border-strong bg-surface-2 hover:bg-surface-3"
            >
              <RefreshCw
                className={cn("size-3.5", historyLoading && "animate-spin")}
              />
              Refresh
            </Button>

            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => logout()}
              className="gap-1.5 text-muted-foreground hover:text-foreground"
            >
              <LogOut className="size-3.5" />
              Sign Out
            </Button>
          </div>
        )}
      </header>

      {/* Auth Checking / Auth Gate / Authenticated Workspace */}
      {authStatus === "checking" ? (
        <div
          className="surface-optical mx-auto max-w-lg space-y-4 rounded-2xl border border-border-strong/75 bg-card p-6 sm:p-8"
          aria-busy="true"
        >
          <div className="flex items-center gap-3">
            <OpticalAperture size="sm" variant="scanning" />
            <div className="flex-1 space-y-2">
              <div className="optical-shimmer h-5 w-1/2 rounded bg-surface-2" />
              <div className="optical-shimmer h-3.5 w-3/4 rounded bg-surface-2" />
            </div>
          </div>
          <div className="optical-shimmer h-10 w-full rounded-lg bg-surface-2" />
        </div>
      ) : authStatus === "unauthenticated" || !token ? (
        <AuthGateCard
          sessionMessage={sessionMessage}
          onLogin={login}
          onRegister={register}
        />
      ) : (
        <div className="space-y-6">
          <ResumeUploadZone
            token={token}
            onUploadComplete={handleUploadComplete}
            onUnauthorized={handleUnauthorized}
          />

          {deleteError && (
            <div
              role="alert"
              className="rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-xs text-destructive"
            >
              {deleteError}
            </div>
          )}

          <div className="grid items-start gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
            <ResumeHistoryList
              items={historyItems}
              total={historyTotal}
              loading={historyLoading}
              error={historyState.error}
              selectedResumeId={selectedResumeId}
              deletingId={deletingId}
              onSelect={(id) => setSelectedResumeId(id)}
              onDelete={handleDeleteResume}
              onRetry={() => setRefreshNonce((n) => n + 1)}
            />

            <ResumeAnalysisView
              resumeId={selectedResumeId}
              token={token}
              onUnauthorized={handleUnauthorized}
            />
          </div>
        </div>
      )}
    </div>
  );
}
