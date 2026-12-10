"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Award,
  Briefcase,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  FileCode2,
  FileText,
  FolderGit2,
  GraduationCap,
  Info,
  Mail,
  Phone,
  RefreshCw,
  Wrench,
} from "lucide-react";

import {
  AnimatedNumber,
  OpticalAperture,
  OpticalRingMeter,
} from "@/components/motion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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

type DossierTab = "all" | "skills" | "experience" | "projects";

function SkillCluster({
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
      <div className="flex items-center justify-between gap-2">
        <h4 className="font-mono text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
          {title}
        </h4>
        <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
          {items.length}
        </span>
      </div>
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

function TimelineRailSection({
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
    <section className="space-y-4">
      <div className="flex items-center justify-between gap-2 border-b border-border/70 pb-3">
        <h3 className="inline-flex items-center gap-2 font-heading text-sm font-semibold text-foreground">
          <Icon className={cn("size-4", iconClassName)} />
          <span>{title}</span>
        </h3>
        <span className="font-mono text-xs tabular-nums text-muted-foreground">
          {items.length}
        </span>
      </div>

      {items.length > 0 ? (
        <ol className="relative space-y-4 border-l border-border-strong/80 pl-5">
          {items.map((entry, idx) => (
            <li key={`${title}-${idx}`} className="relative">
              <span
                aria-hidden="true"
                className="absolute -left-[25px] top-2 size-2 rounded-full border border-background bg-primary"
              />
              <p className="break-words text-sm leading-relaxed text-foreground/90">
                {entry}
              </p>
            </li>
          ))}
        </ol>
      ) : (
        <p className="text-xs leading-relaxed text-muted-foreground">
          {emptyMessage}
        </p>
      )}
    </section>
  );
}

function IndexedRecordSection({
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
    <section className="space-y-4">
      <div className="flex items-center justify-between gap-2 border-b border-border/70 pb-3">
        <h3 className="inline-flex items-center gap-2 font-heading text-sm font-semibold text-foreground">
          <Icon className={cn("size-4", iconClassName)} />
          <span>{title}</span>
        </h3>
        <span className="font-mono text-xs tabular-nums text-muted-foreground">
          {items.length}
        </span>
      </div>

      {items.length > 0 ? (
        <ul className="divide-y divide-border/70">
          {items.map((entry, idx) => (
            <li
              key={`${title}-${idx}`}
              className="flex items-start gap-3 py-3 first:pt-0 last:pb-0"
            >
              <span className="mt-0.5 font-mono text-[11px] tabular-nums text-primary/80">
                {String(idx + 1).padStart(2, "0")}
              </span>
              <span className="break-words text-sm leading-relaxed text-foreground/90">
                {entry}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-xs leading-relaxed text-muted-foreground">
          {emptyMessage}
        </p>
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
  const [activeTab, setActiveTab] = useState<DossierTab>("all");
  const [showRawText, setShowRawText] = useState(false);
  const [copiedText, setCopiedText] = useState(false);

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
      <div className="surface-optical flex min-h-[360px] flex-col items-center justify-center rounded-2xl border border-dashed border-border-strong/80 bg-card/60 p-8 text-center">
        <OpticalAperture size="lg" variant="ambient" className="mb-4" />
        <h3 className="font-heading text-base font-semibold text-foreground">
          Select or upload a resume
        </h3>
        <p className="mt-1.5 max-w-md text-sm leading-relaxed text-muted-foreground">
          Upload a PDF resume above or choose an existing document from your archive to
          inspect candidate details, field coverage, and PyMuPDF text extraction.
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
      <div
        className="surface-optical space-y-5 rounded-2xl border border-border-strong/75 bg-card p-6"
        aria-label="Loading resume analysis"
        aria-busy="true"
      >
        <div className="flex items-center gap-3">
          <OpticalAperture size="sm" variant="scanning" />
          <div className="flex-1 space-y-2">
            <div className="optical-shimmer h-5 w-1/2 rounded bg-surface-2" />
            <div className="optical-shimmer h-3.5 w-1/3 rounded bg-surface-2" />
          </div>
        </div>
        <div className="grid gap-4 border-t border-border/70 pt-5 lg:grid-cols-[1fr_240px]">
          <div className="space-y-3">
            <div className="optical-shimmer h-20 rounded-xl bg-surface-2" />
            <div className="optical-shimmer h-24 rounded-xl bg-surface-2" />
          </div>
          <div className="optical-shimmer h-44 rounded-xl bg-surface-2" />
        </div>
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="surface-optical space-y-3 rounded-2xl border border-destructive/40 bg-destructive/5 p-6">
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

  const tabs: Array<{ id: DossierTab; label: string; count?: number }> = [
    { id: "all", label: "Full Dossier" },
    { id: "skills", label: "Skills", count: coverage?.totalSkillsCount ?? 0 },
    {
      id: "experience",
      label: "Experience & Education",
      count:
        (analysis?.work_experience.length ?? 0) +
        (analysis?.education.length ?? 0),
    },
    {
      id: "projects",
      label: "Projects & Certs",
      count:
        (analysis?.projects.length ?? 0) + (analysis?.certifications.length ?? 0),
    },
  ];

  async function handleCopyRawText() {
    if (!rawText || typeof navigator === "undefined" || !navigator.clipboard) {
      return;
    }
    try {
      await navigator.clipboard.writeText(rawText);
      setCopiedText(true);
      window.setTimeout(() => setCopiedText(false), 1800);
    } catch {
      // Ignore clipboard permission errors in restricted contexts
    }
  }

  return (
    <div key={detail.id} className="optical-page-enter space-y-5">
      {/* Band 1: Asymmetric Candidate Identity + Optical Aperture Coverage Meter */}
      <section className="surface-optical overflow-hidden rounded-2xl border border-border-strong/75 bg-card">
        <div className="grid lg:grid-cols-[minmax(0,1fr)_270px]">
          {/* Candidate Identity & Contact */}
          <div className="space-y-4 p-5 sm:p-6">
            <div className="flex flex-wrap items-center gap-2">
              <Badge
                variant="outline"
                className={cn(
                  "font-mono text-[10px] uppercase tracking-wider",
                  detail.processing_status === "completed"
                    ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                    : detail.processing_status === "failed"
                      ? "border-destructive/40 bg-destructive/10 text-destructive"
                      : "border-amber-500/35 bg-amber-500/10 text-amber-700 dark:text-amber-300"
                )}
              >
                Status: {detail.processing_status}
              </Badge>
              {detail.page_count !== null && (
                <Badge
                  variant="outline"
                  className="border-border-strong bg-surface-2 font-mono text-[10px] tabular-nums text-muted-foreground"
                >
                  {detail.page_count}{" "}
                  {detail.page_count === 1 ? "page" : "pages"}
                </Badge>
              )}
              <Badge
                variant="outline"
                className="border-border-strong bg-surface-2 font-mono text-[10px] tabular-nums text-muted-foreground"
              >
                {formatFileSize(detail.file_size_bytes)}
              </Badge>
              <span className="truncate font-mono text-[11px] text-muted-foreground">
                {detail.original_filename}
              </span>
            </div>

            <div className="space-y-2">
              <h2 className="font-heading text-xl font-semibold tracking-tight text-foreground sm:text-2xl">
                {analysis?.full_name?.trim() || (
                  <span className="text-muted-foreground">
                    Candidate name not detected
                  </span>
                )}
              </h2>

              <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <span className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface-2 px-2.5 py-1">
                  <Mail className="size-3.5 text-primary" />
                  <span className="break-all font-mono text-[11px] text-foreground/90">
                    {analysis?.email ?? "Email not detected"}
                  </span>
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface-2 px-2.5 py-1">
                  <Phone className="size-3.5 text-[var(--brand-cyan)]" />
                  <span className="font-mono text-[11px] text-foreground/90">
                    {analysis?.phone ?? "Phone not detected"}
                  </span>
                </span>
                <span className="font-mono text-[11px] text-muted-foreground">
                  Uploaded {formatUploadDate(detail.uploaded_at)}
                </span>
              </div>
            </div>

            {detail.processing_status === "failed" && (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-xl border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive"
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

            {analysis && (
              <div className="border-t border-border/70 pt-3.5">
                <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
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
            )}
          </div>

          {/* Optical Aperture Extraction Coverage Ring */}
          {coverage && (
            <div className="flex flex-col items-center justify-center border-t border-border/75 bg-surface-2/50 p-5 text-center lg:border-l lg:border-t-0">
              <OpticalRingMeter
                value={coverage.coveragePercent}
                size={124}
                strokeWidth={7}
                sublabel={`${coverage.detectedCount}/${coverage.totalFields} fields`}
                ariaLabel="Structured field extraction coverage"
              />
              <p className="mt-3 font-heading text-xs font-semibold text-foreground">
                Parser Extraction Coverage
              </p>
              <p className="mt-1 max-w-[200px] text-[11px] leading-relaxed text-muted-foreground">
                Detected structured fields only — not an AI or ATS resume score.
              </p>
            </div>
          )}
        </div>

        {/* Compact Field Detection Matrix */}
        {coverage && (
          <div className="border-t border-border/75 bg-surface-2/35 px-5 py-3.5 sm:px-6">
            <div className="flex flex-wrap items-center gap-2">
              {coverage.fields.map((field) => (
                <span
                  key={field.label}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[11px] font-medium",
                    field.present
                      ? "border-primary/30 bg-primary/[0.08] text-foreground"
                      : "border-border/70 bg-background/50 text-muted-foreground"
                  )}
                >
                  <CheckCircle2
                    className={cn(
                      "size-3 shrink-0",
                      field.present
                        ? "text-[var(--brand-cyan)]"
                        : "text-muted-foreground/35"
                    )}
                  />
                  <span>{field.label}</span>
                </span>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Band 2 & 3: Interactive Structured Dossier Sections */}
      {analysis && coverage && (
        <>
          <div
            role="tablist"
            aria-label="Resume dossier sections"
            className="flex flex-wrap items-center gap-2 border-b border-border/80 pb-3"
          >
            {tabs.map((tab) => {
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setActiveTab(tab.id)}
                  className={cn(
                    "inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50",
                    active
                      ? "border-primary/45 bg-primary/12 text-primary"
                      : "border-border bg-surface-2 text-muted-foreground hover:border-border-strong hover:text-foreground"
                  )}
                >
                  <span>{tab.label}</span>
                  {tab.count !== undefined && (
                    <span className="font-mono text-[11px] tabular-nums opacity-85">
                      {tab.count}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {/* Skills Matrix */}
          {(activeTab === "all" || activeTab === "skills") && (
            <section className="optical-page-enter surface-optical space-y-5 rounded-2xl border border-border-strong/75 bg-card p-5 sm:p-6">
              <div className="flex items-center justify-between gap-2 border-b border-border/70 pb-3.5">
                <h3 className="inline-flex items-center gap-2 font-heading text-sm font-semibold text-foreground">
                  <Wrench className="size-4 text-[var(--brand-cyan)]" />
                  <span>Identified Skills &amp; Languages</span>
                </h3>
                <span className="font-mono text-xs text-muted-foreground">
                  <AnimatedNumber value={coverage.totalSkillsCount} /> total detected
                </span>
              </div>

              <div className="space-y-5 divide-y divide-border/70">
                <SkillCluster
                  title="Technical Skills"
                  items={analysis.technical_skills}
                  emptyLabel="No technical skills detected in the extracted text."
                  pillClassName="inline-flex items-center rounded-md border border-primary/30 bg-primary/[0.08] px-2.5 py-1 text-xs font-medium leading-snug text-foreground"
                />

                <div className="pt-5">
                  <SkillCluster
                    title="Soft Skills"
                    items={analysis.soft_skills}
                    emptyLabel="No soft skills detected in the extracted text."
                    pillClassName="inline-flex items-center rounded-md border border-[var(--brand-cyan)]/30 bg-[var(--brand-cyan)]/[0.08] px-2.5 py-1 text-xs font-medium leading-snug text-foreground"
                  />
                </div>

                <div className="pt-5">
                  <SkillCluster
                    title="Languages"
                    items={analysis.languages}
                    emptyLabel="No languages detected in the extracted text."
                    pillClassName="inline-flex items-center rounded-md border border-[var(--brand-violet)]/30 bg-[var(--brand-violet)]/[0.08] px-2.5 py-1 text-xs font-medium leading-snug text-foreground"
                  />
                </div>
              </div>
            </section>
          )}

          {/* Experience & Education Timeline Split */}
          {(activeTab === "all" || activeTab === "experience") && (
            <div className="optical-page-enter surface-optical grid gap-6 rounded-2xl border border-border-strong/75 bg-card p-5 sm:p-6 lg:grid-cols-2">
              <TimelineRailSection
                icon={Briefcase}
                iconClassName="text-primary"
                title="Work Experience"
                items={analysis.work_experience}
                emptyMessage="No work experience section detected in this PDF."
              />
              <TimelineRailSection
                icon={GraduationCap}
                iconClassName="text-[var(--brand-cyan)]"
                title="Education"
                items={analysis.education}
                emptyMessage="No education section detected in this PDF."
              />
            </div>
          )}

          {/* Projects & Certifications Split */}
          {(activeTab === "all" || activeTab === "projects") && (
            <div className="optical-page-enter surface-optical grid gap-6 rounded-2xl border border-border-strong/75 bg-card p-5 sm:p-6 lg:grid-cols-2">
              <IndexedRecordSection
                icon={FolderGit2}
                iconClassName="text-[var(--brand-violet)]"
                title="Projects"
                items={analysis.projects}
                emptyMessage="No projects section detected in this PDF."
              />
              <IndexedRecordSection
                icon={Award}
                iconClassName="text-amber-500"
                title="Certifications"
                items={analysis.certifications}
                emptyMessage="No certifications section detected in this PDF."
              />
            </div>
          )}
        </>
      )}

      {/* Extraction Method & Limitations */}
      <section className="rounded-xl border border-border bg-surface-2/60 p-4 sm:p-5">
        <div className="flex items-start gap-2.5">
          <Info className="mt-0.5 size-4 shrink-0 text-primary" />
          <div className="space-y-1 text-xs leading-relaxed text-muted-foreground">
            <p className="font-semibold text-foreground">
              Extraction Method &amp; Limitations
            </p>
            <p>
              Text is extracted server-side with PyMuPDF and parsed using deterministic
              section headings, regex contact matching, and curated skill dictionaries.
              Complex multi-column layouts or unlabelled headings may leave certain
              fields blank rather than fabricating data. OCR for scanned image-only PDFs
              and semantic job scoring are reserved for upcoming milestones.
            </p>
          </div>
        </div>
      </section>

      {/* Band 5: Expandable Raw Extracted Text Inspector */}
      <section className="surface-optical overflow-hidden rounded-2xl border border-border-strong/75 bg-card">
        <div className="flex items-center justify-between gap-2 px-5 py-3.5">
          <button
            type="button"
            onClick={() => setShowRawText((prev) => !prev)}
            aria-expanded={showRawText}
            className="flex flex-1 items-center justify-between gap-3 rounded text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
          >
            <div className="flex flex-wrap items-center gap-2">
              <FileCode2 className="size-4 text-primary" />
              <span className="font-heading text-sm font-semibold text-foreground">
                Raw Extracted Text
              </span>
              <span className="font-mono text-xs tabular-nums text-muted-foreground">
                ({rawText.length.toLocaleString()} chars)
              </span>
            </div>
            {showRawText ? (
              <ChevronUp className="size-4 text-muted-foreground" />
            ) : (
              <ChevronDown className="size-4 text-muted-foreground" />
            )}
          </button>

          {showRawText && rawText && (
            <Button
              type="button"
              variant="outline"
              size="xs"
              onClick={() => void handleCopyRawText()}
              className="ml-2 shrink-0 gap-1 border-border-strong bg-surface-2"
            >
              {copiedText ? (
                <>
                  <Check className="size-3 text-emerald-500" />
                  Copied
                </>
              ) : (
                <>
                  <Copy className="size-3" />
                  Copy
                </>
              )}
            </Button>
          )}
        </div>

        {showRawText && (
          <div className="optical-page-enter border-t border-border/80 bg-surface-2/40 p-4 sm:p-5">
            {rawText ? (
              <pre className="max-h-96 overflow-y-auto whitespace-pre-wrap break-words rounded-xl border border-border bg-background p-4 font-mono text-xs leading-relaxed text-muted-foreground">
                {rawText}
              </pre>
            ) : (
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <FileText className="size-4" />
                <span>No extracted text available for this resume.</span>
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
