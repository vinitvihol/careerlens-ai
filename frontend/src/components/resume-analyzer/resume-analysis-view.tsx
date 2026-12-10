"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Award,
  Briefcase,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileCode2,
  FileText,
  FolderGit2,
  GraduationCap,
  Info,
  Mail,
  Phone,
  RefreshCw,
  User as UserIcon,
  Wrench,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Separator } from "@/components/ui/separator";
import {
  ApiClientError,
  fetchResumeAnalysis,
  fetchResumeById,
} from "@/lib/api-client";
import { cn } from "cn";
import type {
  ResumeAnalysisResponse,
  ResumeDetailResponse,
} from "@/types/resumes";
import {
  computeExtractionCoverage,
  formatFileSize,
  formatUploadDate,
} from "./formatters";

interface ResumeAnalysisViewProps {
  resumeId: string | null;
  token: string;
  onUnauthorized: () => void;
}

function SkillGroup({
  title,
  items,
  emptyLabel,
  pillClassName,
}: {
  title: string;
  items: string[];
  emptyLabel: string;
  pillClassName: string;
}) {
  return (
    <div className="space-y-2.5">
      <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        {title} ({items.length})
      </h4>
      {items.length > 0 ? (
        <ul aria-label={title} className="flex flex-wrap gap-2">
          {items.map((item) => (
            <li key={item} className={pillClassName}>
              {item}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-xs text-muted-foreground">{emptyLabel}</p>
      )}
    </div>
  );
}

function StructuredListSection({
  icon: Icon,
  iconClassName,
  title,
  items,
  emptyMessage,
}: {
  icon: React.ComponentType<{ className?: string }>;
  iconClassName?: string;
  title: string;
  items: string[];
  emptyMessage: string;
}) {
  return (
    <section className="rounded-xl border border-border bg-card p-5">
      <div className="flex items-center justify-between gap-2">
        <h3 className="inline-flex items-center gap-2 text-sm font-semibold text-foreground">
          <Icon className={cn("size-4", iconClassName)} />
          <span>{title}</span>
        </h3>
        <span className="font-mono text-xs text-muted-foreground">
          {items.length}
        </span>
      </div>

      {items.length > 0 ? (
        <ul className="mt-3.5 space-y-2.5 text-sm leading-relaxed text-muted-foreground">
          {items.map((entry, idx) => (
            <li
              key={`${title}-${idx}`}
              className="flex items-start gap-2.5 rounded-lg border border-border/50 bg-muted/20 px-3.5 py-2.5"
            >
              <span className="mt-2 size-1.5 shrink-0 rounded-full bg-primary" />
              <span className="break-words text-foreground/90">{entry}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-xs text-muted-foreground">{emptyMessage}</p>
      )}
    </section>
  );
}

export function ResumeAnalysisView({
  resumeId,
  token,
  onUnauthorized,
}: ResumeAnalysisViewProps) {
  const [retryNonce, setRetryNonce] = useState(0);
  const [showRawText, setShowRawText] = useState(false);
  const [fetchState, setFetchState] = useState<{
    resolvedKey: string | null;
    detail: ResumeDetailResponse | null;
    analysisResp: ResumeAnalysisResponse | null;
    error: string | null;
  }>({
    resolvedKey: null,
    detail: null,
    analysisResp: null,
    error: null,
  });

  const currentRequestKey = resumeId ? `${resumeId}|${token}|${retryNonce}` : null;

  useEffect(() => {
    if (!resumeId || !currentRequestKey) return;

    const controller = new AbortController();
    let active = true;
    const keyForCall = currentRequestKey;

    Promise.all([
      fetchResumeById(resumeId, token, { signal: controller.signal }),
      fetchResumeAnalysis(resumeId, token, { signal: controller.signal }),
    ])
      .then(([detail, analysisResp]) => {
        if (!active) return;
        setFetchState({
          resolvedKey: keyForCall,
          detail,
          analysisResp,
          error: null,
        });
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        if (err instanceof ApiClientError && err.statusCode === 401) {
          onUnauthorized();
          return;
        }
        setFetchState({
          resolvedKey: keyForCall,
          detail: null,
          analysisResp: null,
          error:
            err instanceof ApiClientError
              ? err.message
              : "Unable to load resume analysis.",
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [resumeId, token, currentRequestKey, onUnauthorized]);

  if (!resumeId) {
    return (
      <div className="flex min-h-[320px] flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card/40 p-8 text-center">
        <FileText className="mb-3 size-9 text-muted-foreground/60" />
        <h3 className="text-base font-semibold text-foreground">
          Select or upload a resume
        </h3>
        <p className="mt-1.5 max-w-md text-sm leading-relaxed text-muted-foreground">
          Upload a PDF resume above or select an existing file from your history to inspect extracted text and structured profile fields.
        </p>
      </div>
    );
  }

  const loading = fetchState.resolvedKey !== currentRequestKey;
  const detail = loading ? null : fetchState.detail;
  const analysisResp = loading ? null : fetchState.analysisResp;
  const error = loading ? null : fetchState.error;

  if (loading) {
    return (
      <div className="space-y-4 rounded-xl border border-border bg-card p-6" aria-label="Loading resume analysis">
        <div className="space-y-2">
          <div className="h-6 w-2/3 animate-pulse rounded bg-muted" />
          <div className="h-4 w-1/3 animate-pulse rounded bg-muted" />
        </div>
        <Separator />
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="h-20 animate-pulse rounded-lg bg-muted" />
          <div className="h-20 animate-pulse rounded-lg bg-muted" />
        </div>
        <div className="h-28 animate-pulse rounded-lg bg-muted" />
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="space-y-3 rounded-xl border border-destructive/40 bg-destructive/5 p-6">
        <div className="flex items-center gap-2 text-sm font-semibold text-destructive">
          <AlertCircle className="size-4" />
          <span>Failed to load resume details</span>
        </div>
        <p className="text-sm text-muted-foreground">
          {error ?? "Resume record could not be loaded."}
        </p>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => setRetryNonce((c) => c + 1)}
          className="gap-1.5"
        >
          <RefreshCw className="size-3.5" />
          Retry
        </Button>
      </div>
    );
  }

  const analysis = analysisResp?.analysis ?? detail.structured_analysis;
  const coverage = analysis ? computeExtractionCoverage(analysis) : null;
  const rawText = detail.extracted_text ?? "";

  return (
    <div className="space-y-5">
      {/* Resume Summary Header */}
      <section className="rounded-xl border border-border bg-card p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge
                variant="outline"
                className={
                  detail.processing_status === "completed"
                    ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                    : detail.processing_status === "failed"
                      ? "border-destructive/40 bg-destructive/10 text-destructive"
                      : "border-amber-500/35 bg-amber-500/10 text-amber-700 dark:text-amber-300"
                }
              >
                Status: {detail.processing_status}
              </Badge>
              {detail.page_count !== null && (
                <Badge variant="outline" className="text-xs text-muted-foreground">
                  {detail.page_count} {detail.page_count === 1 ? "page" : "pages"}
                </Badge>
              )}
              <Badge variant="outline" className="text-xs text-muted-foreground">
                {formatFileSize(detail.file_size_bytes)}
              </Badge>
            </div>
            <h3 className="break-words text-lg font-semibold text-foreground">
              {detail.original_filename}
            </h3>
            <p className="text-xs text-muted-foreground">
              Uploaded {formatUploadDate(detail.uploaded_at)}
            </p>
          </div>
        </div>

        {detail.processing_status === "failed" && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2.5 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive"
          >
            <AlertTriangle className="mt-0.5 size-4 shrink-0" />
            <div className="space-y-1">
              <p className="font-medium">Text extraction did not succeed</p>
              <p className="text-xs leading-relaxed text-foreground/85">
                {detail.error_message ??
                  "The backend could not extract selectable text from this PDF."}
              </p>
            </div>
          </div>
        )}
      </section>

      {analysis && coverage && (
        <>
          {/* Extraction Coverage (distinct from resume quality) */}
          <section className="rounded-xl border border-border bg-card p-5 sm:p-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1">
                <h3 className="text-sm font-semibold text-foreground">
                  Extraction Coverage
                </h3>
                <p className="text-xs text-muted-foreground">
                  Measures how many structured fields were detected by the parser — not an AI resume quality or ATS score.
                </p>
              </div>
              <span className="font-mono text-lg font-semibold text-primary">
                {coverage.detectedCount}/{coverage.totalFields} fields ({coverage.coveragePercent}%)
              </span>
            </div>

            <div className="mt-4">
              <Progress
                value={coverage.coveragePercent}
                aria-label="Structured field extraction coverage"
              />
            </div>

            <div className="mt-4 grid gap-2 sm:grid-cols-3">
              {coverage.fields.map((field) => (
                <div
                  key={field.label}
                  className={cn(
                    "flex items-center gap-2 rounded-lg border px-3 py-2 text-xs",
                    field.present
                      ? "border-primary/25 bg-primary/[0.06] text-foreground"
                      : "border-border/60 bg-muted/20 text-muted-foreground"
                  )}
                >
                  <CheckCircle2
                    className={cn(
                      "size-3.5 shrink-0",
                      field.present ? "text-[var(--brand-cyan)]" : "text-muted-foreground/40"
                    )}
                  />
                  <span>{field.label}</span>
                </div>
              ))}
            </div>
          </section>

          {/* Candidate Profile & Contact Information */}
          <section className="rounded-xl border border-border bg-card p-5 sm:p-6">
            <h3 className="inline-flex items-center gap-2 text-sm font-semibold text-foreground">
              <UserIcon className="size-4 text-primary" />
              <span>Candidate Profile &amp; Contact Information</span>
            </h3>

            <div className="mt-4 grid gap-3 sm:grid-cols-3">
              <div className="rounded-lg border border-border/70 bg-muted/20 p-3.5">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                  Full Name
                </p>
                <p className="mt-1 break-words text-sm font-medium text-foreground">
                  {analysis.full_name ?? (
                    <span className="font-normal text-muted-foreground">Not detected</span>
                  )}
                </p>
              </div>

              <div className="rounded-lg border border-border/70 bg-muted/20 p-3.5">
                <p className="inline-flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                  <Mail className="size-3" /> Email
                </p>
                <p className="mt-1 break-words text-sm font-medium text-foreground">
                  {analysis.email ?? (
                    <span className="font-normal text-muted-foreground">Not detected</span>
                  )}
                </p>
              </div>

              <div className="rounded-lg border border-border/70 bg-muted/20 p-3.5">
                <p className="inline-flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                  <Phone className="size-3" /> Phone
                </p>
                <p className="mt-1 break-words text-sm font-medium text-foreground">
                  {analysis.phone ?? (
                    <span className="font-normal text-muted-foreground">Not detected</span>
                  )}
                </p>
              </div>
            </div>

            <div className="mt-4 rounded-lg border border-border/70 bg-muted/20 p-4">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                Professional Summary
              </p>
              <p className="mt-1.5 text-sm leading-relaxed text-foreground/90">
                {analysis.professional_summary ?? (
                  <span className="text-muted-foreground">
                    No dedicated summary or objective section was detected.
                  </span>
                )}
              </p>
            </div>
          </section>

          {/* Categorized Skills */}
          <section className="space-y-5 rounded-xl border border-border bg-card p-5 sm:p-6">
            <div className="flex items-center justify-between">
              <h3 className="inline-flex items-center gap-2 text-sm font-semibold text-foreground">
                <Wrench className="size-4 text-[var(--brand-cyan)]" />
                <span>Identified Skills &amp; Languages</span>
              </h3>
              <span className="font-mono text-xs text-muted-foreground">
                {coverage.totalSkillsCount} total
              </span>
            </div>

            <SkillGroup
              title="Technical Skills"
              items={analysis.technical_skills}
              emptyLabel="No technical skills detected in the extracted text."
              pillClassName="inline-flex items-center rounded-md border border-slate-300/90 bg-slate-100 px-2.5 py-1 text-xs font-medium leading-snug text-slate-800 dark:border-blue-400/30 dark:bg-slate-800/90 dark:text-slate-100"
            />

            <Separator />

            <SkillGroup
              title="Soft Skills"
              items={analysis.soft_skills}
              emptyLabel="No soft skills detected in the extracted text."
              pillClassName="inline-flex items-center rounded-md border border-slate-300/90 bg-slate-100 px-2.5 py-1 text-xs font-medium leading-snug text-slate-800 dark:border-cyan-400/30 dark:bg-slate-800/90 dark:text-slate-100"
            />

            <Separator />

            <SkillGroup
              title="Languages"
              items={analysis.languages}
              emptyLabel="No languages detected in the extracted text."
              pillClassName="inline-flex items-center rounded-md border border-slate-300/90 bg-slate-100 px-2.5 py-1 text-xs font-medium leading-snug text-slate-800 dark:border-violet-400/30 dark:bg-slate-800/90 dark:text-slate-100"
            />
          </section>

          {/* Experience, Education, Projects, Certifications */}
          <div className="grid gap-5 lg:grid-cols-2">
            <StructuredListSection
              icon={Briefcase}
              iconClassName="text-primary"
              title="Work Experience"
              items={analysis.work_experience}
              emptyMessage="No work experience section detected in this PDF."
            />
            <StructuredListSection
              icon={GraduationCap}
              iconClassName="text-[var(--brand-cyan)]"
              title="Education"
              items={analysis.education}
              emptyMessage="No education section detected in this PDF."
            />
            <StructuredListSection
              icon={FolderGit2}
              iconClassName="text-[var(--brand-violet)]"
              title="Projects"
              items={analysis.projects}
              emptyMessage="No projects section detected in this PDF."
            />
            <StructuredListSection
              icon={Award}
              iconClassName="text-amber-500"
              title="Certifications"
              items={analysis.certifications}
              emptyMessage="No certifications section detected in this PDF."
            />
          </div>
        </>
      )}

      {/* Extraction Quality & Limitations */}
      <section className="rounded-xl border border-border/80 bg-muted/25 p-5">
        <div className="flex items-start gap-2.5">
          <Info className="mt-0.5 size-4 shrink-0 text-primary" />
          <div className="space-y-1 text-xs leading-relaxed text-muted-foreground">
            <p className="font-semibold text-foreground">
              Extraction Method &amp; Limitations
            </p>
            <p>
              Text is extracted server-side with PyMuPDF and parsed using deterministic section headings, regex contact matching, and curated skill dictionaries. Complex multi-column layouts or unlabelled custom headings may leave certain fields blank rather than fabricating data. OCR for scanned image-only PDFs and semantic job scoring are reserved for upcoming milestones.
            </p>
          </div>
        </div>
      </section>

      {/* Collapsible Raw Extracted Text */}
      <section className="rounded-xl border border-border bg-card">
        <button
          type="button"
          onClick={() => setShowRawText((prev) => !prev)}
          aria-expanded={showRawText}
          className="flex w-full items-center justify-between gap-3 px-5 py-4 text-left transition-colors hover:bg-muted/30"
        >
          <div className="flex items-center gap-2">
            <FileCode2 className="size-4 text-primary" />
            <span className="text-sm font-semibold text-foreground">
              Raw Extracted Text
            </span>
            <span className="font-mono text-xs text-muted-foreground">
              ({rawText.length.toLocaleString()} chars)
            </span>
          </div>
          {showRawText ? (
            <ChevronUp className="size-4 text-muted-foreground" />
          ) : (
            <ChevronDown className="size-4 text-muted-foreground" />
          )}
        </button>

        {showRawText && (
          <div className="border-t border-border/80 p-5">
            {rawText ? (
              <pre className="max-h-96 overflow-y-auto whitespace-pre-wrap break-words rounded-lg border border-border/70 bg-background p-4 font-mono text-xs leading-relaxed text-muted-foreground">
                {rawText}
              </pre>
            ) : (
              <p className="text-xs text-muted-foreground">
                No extracted text available for this resume.
              </p>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
