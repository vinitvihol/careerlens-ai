"use client";

import Link from "next/link";
import { AlertCircle, ArrowUpRight, CheckCircle2, FileText, Upload } from "lucide-react";

import {
  formatFileSize,
  formatUploadDate,
} from "@/components/resume-analyzer/formatters";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "cn";
import type { ResumeSummaryResponse } from "@/types/resumes";

interface ResumeSelectorBarProps {
  resumes: ResumeSummaryResponse[];
  selectedResumeId: string | null;
  loading: boolean;
  error: string | null;
  onSelectResume: (resumeId: string) => void;
  onRetry: () => void;
}

export function ResumeSelectorBar({
  resumes,
  selectedResumeId,
  loading,
  error,
  onSelectResume,
  onRetry,
}: ResumeSelectorBarProps) {
  const completedResumes = resumes.filter(
    (item) => item.processing_status === "completed"
  );
  const nonCompletedCount = resumes.length - completedResumes.length;
  const activeResume =
    completedResumes.find((item) => item.id === selectedResumeId) ?? null;

  if (loading) {
    return (
      <div
        className="optical-shimmer h-20 rounded-2xl border border-border bg-card"
        aria-label="Loading uploaded resumes"
        aria-busy="true"
      />
    );
  }

  if (error) {
    return (
      <div
        role="alert"
        className="flex flex-col items-start justify-between gap-3 rounded-2xl border border-destructive/35 bg-destructive/10 p-4 sm:flex-row sm:items-center"
      >
        <div className="flex items-start gap-2.5 text-sm text-destructive">
          <AlertCircle className="mt-0.5 size-4 shrink-0" />
          <div>
            <p className="font-medium">Unable to load your uploaded resumes</p>
            <p className="mt-0.5 text-xs opacity-90">{error}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onRetry}
          className={cn(
            buttonVariants({ variant: "outline", size: "sm" }),
            "border-destructive/40 bg-background/70"
          )}
        >
          Retry
        </button>
      </div>
    );
  }

  if (completedResumes.length === 0) {
    return (
      <div className="surface-optical flex flex-col items-start justify-between gap-4 rounded-2xl border border-dashed border-border-strong bg-card p-5 sm:flex-row sm:items-center">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <FileText className="size-4 text-primary" />
            <h2 className="font-heading text-sm font-semibold text-foreground">
              {resumes.length === 0
                ? "Upload a resume to begin matching"
                : "No completed resume analyses available"}
            </h2>
          </div>
          <p className="text-xs leading-relaxed text-muted-foreground">
            {resumes.length === 0
              ? "Job Matching compares your parsed PDF resume against indexed jobs. Upload a text-based PDF resume first."
              : `You have ${resumes.length} uploaded ${resumes.length === 1 ? "file" : "files"}, but none completed text extraction (e.g., scanned image-only PDFs cannot be matched).`}
          </p>
        </div>
        <Link
          href="/dashboard/resume-analyzer"
          className={cn(
            buttonVariants({ variant: "default", size: "sm" }),
            "optical-interactive shrink-0 gap-1.5"
          )}
        >
          <Upload className="size-3.5" />
          Open Resume Analyzer
        </Link>
      </div>
    );
  }

  return (
    <section
      aria-label="Target resume selector"
      className="surface-optical rounded-2xl border border-border-strong/75 bg-card p-4 sm:px-5 sm:py-4"
    >
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <label
              htmlFor="matching-resume-select"
              className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-primary"
            >
              Active Candidate Resume
            </label>
            <Badge
              variant="outline"
              className="border-emerald-500/35 bg-emerald-500/10 font-mono text-[10px] uppercase tracking-wider text-emerald-700 dark:text-emerald-300"
            >
              <CheckCircle2 className="mr-1 size-3" />
              {completedResumes.length} Ready
            </Badge>
            {nonCompletedCount > 0 && (
              <span className="font-mono text-[11px] text-muted-foreground">
                ({nonCompletedCount} non-completed excluded)
              </span>
            )}
          </div>

          {activeResume && (
            <p className="truncate font-mono text-xs text-muted-foreground">
              {activeResume.page_count !== null
                ? `${activeResume.page_count} ${activeResume.page_count === 1 ? "page" : "pages"}`
                : "Pages unknown"}{" "}
              · {formatFileSize(activeResume.file_size_bytes)} · Uploaded{" "}
              {formatUploadDate(activeResume.uploaded_at)}
            </p>
          )}
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <select
            id="matching-resume-select"
            value={selectedResumeId ?? ""}
            onChange={(e) => onSelectResume(e.target.value)}
            className="h-10 w-full min-w-0 rounded-xl border border-border-strong bg-surface-2 px-3 text-sm font-medium text-foreground transition-colors focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 sm:w-80"
          >
            {completedResumes.map((resume) => (
              <option key={resume.id} value={resume.id}>
                {resume.original_filename} ({formatUploadDate(resume.uploaded_at)})
              </option>
            ))}
          </select>

          <Link
            href="/dashboard/resume-analyzer"
            className={cn(
              buttonVariants({ variant: "outline", size: "sm" }),
              "h-10 shrink-0 gap-1.5 border-border-strong bg-surface-2 px-3 hover:bg-surface-3"
            )}
          >
            Manage PDFs
            <ArrowUpRight className="size-3.5" />
          </Link>
        </div>
      </div>
    </section>
  );
}
