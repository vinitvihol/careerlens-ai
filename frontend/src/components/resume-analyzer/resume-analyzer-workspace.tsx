"use client";

import { useCallback, useEffect, useState } from "react";
import { Database, LogOut, RefreshCw, UserCheck } from "lucide-react";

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
      {/* Header banner */}
      <div className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-border bg-card p-5 sm:p-6">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant="outline"
              className="border-primary/35 bg-primary/10 text-primary"
            >
              <Database className="mr-1 size-3" />
              Live PostgreSQL &amp; PyMuPDF Pipeline
            </Badge>
            <Badge
              variant="outline"
              className="border-[var(--brand-cyan)]/35 bg-[var(--brand-cyan)]/10 text-[var(--brand-cyan)]"
            >
              /api/resumes/*
            </Badge>
          </div>
          <h2 className="text-2xl font-semibold tracking-tight text-foreground">
            Resume Analyzer
          </h2>
          <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
            Upload PDF resumes to extract multi-page text with PyMuPDF, identify candidate profile details and categorized skills, and persist structured analysis per user account.
          </p>
        </div>

        {authStatus === "authenticated" && user && (
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center gap-2 rounded-lg border border-border bg-muted/40 px-3 py-1.5 text-xs text-muted-foreground">
              <UserCheck className="size-3.5 text-[var(--brand-cyan)]" />
              <span className="max-w-[200px] truncate font-medium text-foreground">
                {user.full_name || user.email}
              </span>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setRefreshNonce((n) => n + 1)}
              disabled={historyLoading}
              className="gap-1.5"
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
      </div>

      {/* Auth Gate or Authenticated Workspace */}
      {authStatus === "checking" ? (
        <div className="mx-auto max-w-lg space-y-3 rounded-xl border border-border bg-card p-6">
          <div className="h-5 w-1/2 animate-pulse rounded bg-muted" />
          <div className="h-4 w-3/4 animate-pulse rounded bg-muted" />
          <div className="h-10 w-full animate-pulse rounded bg-muted" />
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
