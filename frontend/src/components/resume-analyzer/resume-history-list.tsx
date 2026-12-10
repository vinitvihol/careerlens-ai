"use client";

import { useState } from "react";
import {
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  Trash2,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "cn";
import type { ResumeSummaryResponse } from "@/types/resumes";
import { formatFileSize, formatUploadDate } from "./formatters";

interface ResumeHistoryListProps {
  items: ResumeSummaryResponse[];
  total: number;
  loading: boolean;
  error: string | null;
  selectedResumeId: string | null;
  deletingId: string | null;
  onSelect: (resumeId: string) => void;
  onDelete: (resumeId: string) => Promise<void>;
  onRetry: () => void;
}

function StatusBadge({ status }: { status: string }) {
  if (status === "completed") {
    return (
      <Badge
        variant="outline"
        className="border-emerald-500/35 bg-emerald-500/10 text-[11px] text-emerald-700 dark:text-emerald-300"
      >
        <CheckCircle2 className="mr-1 size-3" />
        Completed
      </Badge>
    );
  }
  if (status === "failed") {
    return (
      <Badge
        variant="outline"
        className="border-destructive/40 bg-destructive/10 text-[11px] text-destructive"
      >
        <XCircle className="mr-1 size-3" />
        Failed
      </Badge>
    );
  }
  return (
    <Badge
      variant="outline"
      className="border-amber-500/35 bg-amber-500/10 text-[11px] text-amber-700 dark:text-amber-300"
    >
      <Clock className="mr-1 size-3" />
      {status}
    </Badge>
  );
}

export function ResumeHistoryList({
  items,
  total,
  loading,
  error,
  selectedResumeId,
  deletingId,
  onSelect,
  onDelete,
  onRetry,
}: ResumeHistoryListProps) {
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  return (
    <section
      aria-label="Uploaded resume history"
      className="rounded-xl border border-border bg-card"
    >
      <div className="flex items-center justify-between border-b border-border/80 px-4 py-3.5 sm:px-5">
        <div>
          <h3 className="text-sm font-semibold text-foreground">
            Resume History
          </h3>
          <p className="text-xs text-muted-foreground">
            {loading && items.length === 0
              ? "Loading saved resumes..."
              : `${total} ${total === 1 ? "resume" : "resumes"} stored`}
          </p>
        </div>
      </div>

      {loading && items.length === 0 ? (
        <div className="space-y-2.5 p-4">
          {Array.from({ length: 3 }).map((_, i) => (
            <div
              key={i}
              className="space-y-2 rounded-lg border border-border/60 p-3"
            >
              <div className="h-4 w-3/4 animate-pulse rounded bg-muted" />
              <div className="h-3 w-1/2 animate-pulse rounded bg-muted" />
            </div>
          ))}
        </div>
      ) : error ? (
        <div className="space-y-3 p-4 text-xs">
          <p className="text-destructive">{error}</p>
          <Button type="button" variant="outline" size="sm" onClick={onRetry}>
            Retry
          </Button>
        </div>
      ) : items.length === 0 ? (
        <div className="p-6 text-center">
          <FileText className="mx-auto mb-2.5 size-7 text-muted-foreground/60" />
          <p className="text-sm font-medium text-foreground">
            No resumes uploaded yet
          </p>
          <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
            Upload a PDF above to extract its text and structured career details.
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-border/70">
          {items.map((item) => {
            const isSelected = selectedResumeId === item.id;
            const isConfirming = confirmDeleteId === item.id;
            const isDeleting = deletingId === item.id;

            return (
              <li
                key={item.id}
                className={cn(
                  "p-3.5 transition-colors sm:px-4",
                  isSelected ? "bg-primary/[0.07]" : "hover:bg-muted/30"
                )}
              >
                <div className="flex items-start justify-between gap-2.5">
                  <button
                    type="button"
                    onClick={() => onSelect(item.id)}
                    className="min-w-0 flex-1 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 rounded"
                  >
                    <div className="flex items-center gap-2">
                      <FileText
                        className={cn(
                          "size-4 shrink-0",
                          isSelected ? "text-primary" : "text-muted-foreground"
                        )}
                      />
                      <span
                        className={cn(
                          "truncate text-sm font-medium",
                          isSelected ? "text-primary" : "text-foreground"
                        )}
                      >
                        {item.original_filename}
                      </span>
                    </div>

                    <div className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11px] text-muted-foreground">
                      <span>{formatFileSize(item.file_size_bytes)}</span>
                      {item.page_count !== null && (
                        <span>
                          {item.page_count}{" "}
                          {item.page_count === 1 ? "page" : "pages"}
                        </span>
                      )}
                      <span>{formatUploadDate(item.uploaded_at)}</span>
                    </div>

                    <div className="mt-2">
                      <StatusBadge status={item.processing_status} />
                    </div>
                  </button>

                  <div className="shrink-0">
                    {!isConfirming ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        disabled={isDeleting}
                        onClick={() => setConfirmDeleteId(item.id)}
                        aria-label={`Delete ${item.original_filename}`}
                        className="text-muted-foreground hover:text-destructive"
                      >
                        {isDeleting ? (
                          <Loader2 className="size-3.5 animate-spin" />
                        ) : (
                          <Trash2 className="size-3.5" />
                        )}
                      </Button>
                    ) : null}
                  </div>
                </div>

                {isConfirming && (
                  <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2">
                    <span className="text-[11px] font-medium text-destructive">
                      Delete resume &amp; PDF?
                    </span>
                    <div className="flex items-center gap-1.5">
                      <Button
                        type="button"
                        variant="ghost"
                        size="xs"
                        disabled={isDeleting}
                        onClick={() => setConfirmDeleteId(null)}
                      >
                        Cancel
                      </Button>
                      <Button
                        type="button"
                        variant="destructive"
                        size="xs"
                        disabled={isDeleting}
                        onClick={async () => {
                          await onDelete(item.id);
                          setConfirmDeleteId(null);
                        }}
                      >
                        {isDeleting ? "Deleting..." : "Confirm"}
                      </Button>
                    </div>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
