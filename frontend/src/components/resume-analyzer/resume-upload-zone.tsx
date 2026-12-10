"use client";

import { useRef, useState, type ChangeEvent, type DragEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileUp,
  Loader2,
  ScanLine,
  XCircle,
} from "lucide-react";

import { AnimatedNumber, OpticalAperture } from "@/components/motion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { ApiClientError, uploadResumeFile } from "@/lib/api-client";
import { cn } from "cn";
import type { ResumeDetailResponse } from "@/types/resumes";
import { formatFileSize, validatePdfFile } from "./formatters";

interface ResumeUploadZoneProps {
  token: string;
  onUploadComplete: (resume: ResumeDetailResponse) => void;
  onUnauthorized: () => void;
}

type PipelineStage = "idle" | "uploading" | "processing" | "completed" | "failed";

type StepVisualState = "pending" | "active" | "done" | "error";

interface CompletedSummary {
  filename: string;
  pageCount: number | null;
  status: string;
  errorMessage: string | null;
}

function StepStatusIcon({ state }: { state: StepVisualState }) {
  if (state === "done") {
    return <CheckCircle2 className="size-4 shrink-0 text-emerald-500" />;
  }
  if (state === "error") {
    return <XCircle className="size-4 shrink-0 text-destructive" />;
  }
  if (state === "active") {
    return <Loader2 className="size-4 shrink-0 animate-spin text-[var(--brand-cyan)]" />;
  }
  return <span className="size-2 shrink-0 rounded-full bg-border-strong" />;
}

export function ResumeUploadZone({
  token,
  onUploadComplete,
  onUnauthorized,
}: ResumeUploadZoneProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragActive, setIsDragActive] = useState(false);
  const [stage, setStage] = useState<PipelineStage>("idle");
  const [uploadPercent, setUploadPercent] = useState(0);
  const [activeFileName, setActiveFileName] = useState<string | null>(null);
  const [activeFileSize, setActiveFileSize] = useState<number | null>(null);
  const [completedSummary, setCompletedSummary] =
    useState<CompletedSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isBusy = stage === "uploading" || stage === "processing";

  const handleSelectedFile = async (file: File) => {
    setError(null);
    setCompletedSummary(null);

    const validationError = validatePdfFile(file);
    if (validationError) {
      setStage("idle");
      setError(validationError);
      return;
    }

    setActiveFileName(file.name);
    setActiveFileSize(file.size);
    setUploadPercent(0);
    setStage("uploading");

    try {
      const result = await uploadResumeFile(file, token, {
        onUploadProgress: (percent) => setUploadPercent(percent),
        onStageChange: (nextStage) => setStage(nextStage),
      });

      const failedOnServer = result.processing_status === "failed";
      setCompletedSummary({
        filename: result.original_filename,
        pageCount: result.page_count,
        status: result.processing_status,
        errorMessage: result.error_message,
      });
      setStage(failedOnServer ? "failed" : "completed");
      setUploadPercent(100);
      onUploadComplete(result);
    } catch (err) {
      setStage("idle");
      setUploadPercent(0);
      setActiveFileName(null);
      setActiveFileSize(null);
      if (err instanceof ApiClientError) {
        if (err.statusCode === 401) {
          onUnauthorized();
          return;
        }
        setError(err.message);
      } else {
        setError("Failed to upload resume. Please try again.");
      }
    }
  };

  const handleFileInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) {
      void handleSelectedFile(file);
    }
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    if (!isBusy) {
      setIsDragActive(true);
    }
  };

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragActive(false);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragActive(false);
    if (isBusy) return;

    const file = event.dataTransfer.files?.[0];
    if (file) {
      void handleSelectedFile(file);
    }
  };

  // Compute honest 3-stage pipeline state backed strictly by XHR + server confirmation
  const step1State: StepVisualState =
    stage === "uploading"
      ? "active"
      : stage === "processing" || stage === "completed" || stage === "failed"
        ? "done"
        : "pending";

  const step2State: StepVisualState =
    stage === "processing"
      ? "active"
      : stage === "completed"
        ? "done"
        : stage === "failed"
          ? "error"
          : "pending";

  const step3State: StepVisualState =
    stage === "processing"
      ? "active"
      : stage === "completed"
        ? "done"
        : stage === "failed"
          ? "error"
          : "pending";

  const steps: Array<{
    code: string;
    title: string;
    detail: string;
    state: StepVisualState;
  }> = [
    {
      code: "01",
      title: "PDF Upload",
      detail:
        stage === "uploading"
          ? `Transferring file (${uploadPercent}%)`
          : step1State === "done"
            ? "Binary transferred cleanly"
            : "PDF only · 5 MB maximum",
      state: step1State,
    },
    {
      code: "02",
      title: "PyMuPDF Extraction",
      detail:
        stage === "processing"
          ? "Scanning pages & extracting text..."
          : stage === "completed"
            ? completedSummary?.pageCount !== null && completedSummary?.pageCount !== undefined
              ? `Extracted ${completedSummary.pageCount} ${completedSummary.pageCount === 1 ? "page" : "pages"}`
              : "Multi-page text extracted"
            : stage === "failed"
              ? completedSummary?.errorMessage ?? "Extraction failed on server"
              : "Server-side page & layout parsing",
      state: step2State,
    },
    {
      code: "03",
      title: "Structured Field Mapping",
      detail:
        stage === "processing"
          ? "Awaiting PostgreSQL confirmation..."
          : stage === "completed"
            ? "Persisted to PostgreSQL archive"
            : stage === "failed"
              ? "Skipped due to extraction failure"
              : "Candidate contact, skills & sections",
      state: step3State,
    },
  ];

  const showScanBeam = isDragActive || stage === "processing";

  return (
    <section
      aria-label="Resume PDF upload and processing pipeline"
      className="surface-optical rounded-2xl border border-border-strong/75 bg-card p-5 sm:p-6"
    >
      <div className="grid gap-5 lg:grid-cols-[1.25fr_1fr]">
        {/* Left: Optical Dropzone */}
        <div
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={cn(
            "relative flex flex-col items-center justify-center overflow-hidden rounded-xl border border-dashed px-6 py-6 text-center transition-colors",
            isDragActive
              ? "border-primary bg-primary/[0.08]"
              : stage === "processing"
                ? "border-[var(--brand-cyan)]/55 bg-surface-2/90"
                : "border-border-strong/80 bg-surface-2/60 hover:border-primary/50",
            isBusy && "pointer-events-none"
          )}
        >
          {/* Optical scan sweep bar during drag hover or PyMuPDF backend processing */}
          {showScanBeam && (
            <div
              aria-hidden="true"
              className="optical-scan-line absolute inset-x-0 top-0 h-[2px] bg-gradient-to-r from-transparent via-[var(--brand-cyan)] to-transparent"
            />
          )}

          <input
            ref={inputRef}
            type="file"
            accept=".pdf,application/pdf"
            onChange={handleFileInputChange}
            aria-label="Select PDF resume file"
            className="sr-only"
            disabled={isBusy}
          />

          <div className="mb-3 flex items-center justify-center">
            <OpticalAperture
              size="md"
              variant={isBusy || isDragActive ? "scanning" : "ambient"}
            />
          </div>

          <h2 className="font-heading text-base font-semibold tracking-tight text-foreground">
            {stage === "uploading"
              ? "Uploading PDF to FastAPI..."
              : stage === "processing"
                ? "Running PyMuPDF document scan..."
                : stage === "completed" && completedSummary
                  ? `Ready: ${completedSummary.filename}`
                  : stage === "failed" && completedSummary
                    ? `Scan failed: ${completedSummary.filename}`
                    : "Drop your PDF resume here"}
          </h2>

          <p className="mt-1.5 max-w-md text-xs leading-relaxed text-muted-foreground">
            PDF files up to 5 MB supported via server-side PyMuPDF extraction. Scanned
            image-only PDFs (no OCR) and encrypted PDFs are detected safely; DOCX
            support is deferred.
          </p>

          {!isBusy && (
            <div className="mt-5">
              <Button
                type="button"
                size="lg"
                onClick={() => inputRef.current?.click()}
                className="gap-2 font-medium"
              >
                <FileUp className="size-4" />
                {stage === "completed" || stage === "failed"
                  ? "Upload Another PDF"
                  : "Choose PDF File"}
              </Button>
            </div>
          )}

          {/* Real Upload vs Processing Progress */}
          {isBusy && (
            <div className="mt-5 w-full max-w-md space-y-2.5 text-left">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="truncate font-medium text-foreground">
                  {activeFileName}
                  {activeFileSize !== null && (
                    <span className="ml-1.5 font-mono text-[11px] text-muted-foreground">
                      ({formatFileSize(activeFileSize)})
                    </span>
                  )}
                </span>
                <span className="shrink-0 font-mono text-[11px] font-semibold text-primary">
                  {stage === "uploading" ? (
                    <AnimatedNumber value={uploadPercent} format={(n) => `${n}%`} />
                  ) : (
                    "Scanning"
                  )}
                </span>
              </div>

              {stage === "uploading" ? (
                <Progress
                  value={uploadPercent}
                  aria-label="PDF file upload progress"
                />
              ) : (
                <div className="space-y-1.5">
                  <div className="optical-shimmer h-1.5 w-full rounded-full border border-[var(--brand-cyan)]/35 bg-surface-3">
                    <div className="h-full w-full rounded-full bg-[var(--brand-cyan)]/30" />
                  </div>
                  <p className="inline-flex items-center gap-1.5 font-mono text-[11px] text-[var(--brand-cyan)]">
                    <ScanLine className="size-3.5" />
                    Upload complete. Extracting text &amp; mapping fields...
                  </p>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right: Three-Stage Verification Pipeline */}
        <div className="flex flex-col justify-between rounded-xl border border-border bg-surface-2/75 p-4 sm:p-5">
          <div>
            <div className="flex items-center justify-between gap-2 border-b border-border/80 pb-3">
              <span className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                Extraction Pipeline
              </span>
              <Badge
                variant="outline"
                className={cn(
                  "font-mono text-[10px] uppercase tracking-wider",
                  stage === "completed"
                    ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                    : stage === "failed"
                      ? "border-destructive/40 bg-destructive/10 text-destructive"
                      : isBusy
                        ? "border-[var(--brand-cyan)]/40 bg-[var(--brand-cyan)]/10 text-[var(--brand-cyan)]"
                        : "border-border-strong bg-background/60 text-muted-foreground"
                )}
              >
                {stage === "idle"
                  ? "Ready"
                  : stage === "uploading"
                    ? "Uploading"
                    : stage === "processing"
                      ? "Processing"
                      : stage === "completed"
                        ? "Confirmed"
                        : "Failed"}
              </Badge>
            </div>

            <ol className="mt-3 divide-y divide-border/70">
              {steps.map((step) => (
                <li
                  key={step.code}
                  className="flex items-start justify-between gap-3 py-3 first:pt-1 last:pb-1"
                >
                  <div className="min-w-0 space-y-0.5">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] text-primary">
                        {step.code}
                      </span>
                      <span
                        className={cn(
                          "text-xs font-semibold",
                          step.state === "active"
                            ? "text-foreground"
                            : step.state === "done"
                              ? "text-foreground"
                              : step.state === "error"
                                ? "text-destructive"
                                : "text-muted-foreground"
                        )}
                      >
                        {step.title}
                      </span>
                    </div>
                    <p className="truncate pl-6 text-[11px] text-muted-foreground">
                      {step.detail}
                    </p>
                  </div>

                  <div className="mt-0.5 flex size-5 items-center justify-center">
                    <StepStatusIcon state={step.state} />
                  </div>
                </li>
              ))}
            </ol>
          </div>

          <p className="mt-3 border-t border-border/70 pt-3 text-[11px] leading-relaxed text-muted-foreground">
            Completion badges update only after FastAPI persists the parsed document in
            PostgreSQL.
          </p>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-4 flex items-start gap-2.5 rounded-lg border border-destructive/40 bg-destructive/10 p-3.5 text-xs leading-relaxed text-destructive"
        >
          <AlertCircle className="mt-0.5 size-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </section>
  );
}
