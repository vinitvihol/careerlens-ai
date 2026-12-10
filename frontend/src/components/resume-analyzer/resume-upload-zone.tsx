"use client";

import { useRef, useState, type ChangeEvent, type DragEvent } from "react";
import {
  AlertCircle,
  FileUp,
  Loader2,
  Sparkles,
  UploadCloud,
} from "lucide-react";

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

export function ResumeUploadZone({
  token,
  onUploadComplete,
  onUnauthorized,
}: ResumeUploadZoneProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragActive, setIsDragActive] = useState(false);
  const [stage, setStage] = useState<"idle" | "uploading" | "processing">("idle");
  const [uploadPercent, setUploadPercent] = useState(0);
  const [activeFileName, setActiveFileName] = useState<string | null>(null);
  const [activeFileSize, setActiveFileSize] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isBusy = stage !== "idle";

  const handleSelectedFile = async (file: File) => {
    setError(null);

    const validationError = validatePdfFile(file);
    if (validationError) {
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
      setStage("idle");
      setUploadPercent(0);
      setActiveFileName(null);
      setActiveFileSize(null);
      onUploadComplete(result);
    } catch (err) {
      setStage("idle");
      setUploadPercent(0);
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

  return (
    <div className="rounded-xl border border-border bg-card p-5 sm:p-6">
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={cn(
          "relative flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors",
          isDragActive
            ? "border-primary bg-primary/[0.08]"
            : "border-border/90 bg-muted/20 hover:border-primary/45",
          isBusy && "pointer-events-none opacity-85"
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,application/pdf"
          onChange={handleFileInputChange}
          aria-label="Select PDF resume file"
          className="sr-only"
          disabled={isBusy}
        />

        <div className="mb-3 flex size-12 items-center justify-center rounded-xl border border-primary/30 bg-primary/10 text-primary">
          {isBusy ? (
            <Loader2 className="size-6 animate-spin" />
          ) : (
            <UploadCloud className="size-6" />
          )}
        </div>

        <h3 className="text-base font-semibold text-foreground">
          {stage === "uploading"
            ? "Uploading PDF to server..."
            : stage === "processing"
              ? "Extracting text & analyzing resume..."
              : "Drop your PDF resume here"}
        </h3>

        <p className="mt-1.5 max-w-lg text-xs leading-relaxed text-muted-foreground">
          PDF files up to 5 MB supported via PyMuPDF text extraction. Scanned image-only PDFs (no OCR) and encrypted PDFs are detected safely; DOCX support is deferred.
        </p>

        {!isBusy && (
          <div className="mt-4">
            <Button
              type="button"
              size="lg"
              onClick={() => inputRef.current?.click()}
              className="gap-2"
            >
              <FileUp className="size-4" />
              Choose PDF File
            </Button>
          </div>
        )}

        {/* Distinct Upload vs Server Processing progress */}
        {isBusy && (
          <div className="mt-5 w-full max-w-md space-y-2.5 text-left">
            <div className="flex items-center justify-between text-xs">
              <span className="truncate font-medium text-foreground">
                {activeFileName}
                {activeFileSize !== null && (
                  <span className="ml-1.5 text-muted-foreground">
                    ({formatFileSize(activeFileSize)})
                  </span>
                )}
              </span>
              <span className="shrink-0 font-mono text-[11px] text-primary">
                {stage === "uploading" ? `${uploadPercent}%` : "Processing"}
              </span>
            </div>

            {stage === "uploading" ? (
              <Progress value={uploadPercent} aria-label="PDF file upload progress" />
            ) : (
              <div className="space-y-1.5">
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                  <div className="h-full w-2/3 animate-pulse rounded-full bg-[var(--brand-cyan)]" />
                </div>
                <p className="inline-flex items-center gap-1.5 text-[11px] text-[var(--brand-cyan)]">
                  <Sparkles className="size-3" />
                  File transferred. Running PyMuPDF extraction &amp; structured section parsing on FastAPI...
                </p>
              </div>
            )}
          </div>
        )}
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
    </div>
  );
}
