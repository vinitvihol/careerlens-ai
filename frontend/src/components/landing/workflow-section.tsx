import { Reveal, StaggerItem } from "@/components/motion";
import { cn } from "cn";

interface WorkflowStep {
  step: string;
  label: string;
  status: "Live" | "Planned";
  summary: string;
}

const WORKFLOW_STEPS: WorkflowStep[] = [
  {
    step: "01",
    label: "Authenticate & Upload PDF",
    status: "Live",
    summary:
      "Sign in with JWT auth and upload PDF resumes up to 5 MB with real transfer progress and magic-byte verification.",
  },
  {
    step: "02",
    label: "Extract Structured Profile",
    status: "Live",
    summary:
      "PyMuPDF reads multi-page text server-side and maps contact details, skills, experience, education, and projects.",
  },
  {
    step: "03",
    label: "Search Live Job Catalog",
    status: "Live",
    summary:
      "Filter PostgreSQL job listings by keyword, title, company, location, employment type, and exact required skills.",
  },
  {
    step: "04",
    label: "Score Fit & Track Pipeline",
    status: "Planned",
    summary:
      "Compare parsed resumes against target roles, prioritize missing skills, and manage applications end-to-end.",
  },
];

export function WorkflowSection() {
  return (
    <section
      id="workflow"
      className="relative border-t border-border bg-surface-1/40 py-20 sm:py-28"
      aria-label="Platform workflow"
    >
      <div className="mx-auto max-w-6xl px-5 sm:px-6">
        <Reveal className="mb-12 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-label mb-3.5 text-[var(--brand-cyan)]">
              End-to-End Pipeline
            </p>
            <h2 className="text-display-sm text-foreground">
              From raw PDF to structured signal.
            </h2>
          </div>
          <p className="max-w-sm text-sm leading-relaxed text-muted-foreground">
            Four modular stages engineered around PostgreSQL persistence and strict API
            boundaries.
          </p>
        </Reveal>

        <div className="grid gap-px overflow-hidden rounded-2xl border border-border-strong bg-border sm:grid-cols-2 lg:grid-cols-4">
          {WORKFLOW_STEPS.map((item, idx) => (
            <StaggerItem
              key={item.step}
              index={idx}
              stepMs={55}
              maxDelayMs={220}
              className="flex flex-col justify-between bg-card p-6"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-primary">
                    STEP {item.step}
                  </span>
                  <span
                    className={cn(
                      "rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider",
                      item.status === "Live"
                        ? "border-[var(--brand-cyan)]/35 bg-[var(--brand-cyan)]/10 text-[var(--brand-cyan)]"
                        : "border-border-strong bg-surface-2 text-muted-foreground"
                    )}
                  >
                    {item.status}
                  </span>
                </div>

                <h3 className="mt-4 font-heading text-base font-semibold text-foreground">
                  {item.label}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-muted-foreground">
                  {item.summary}
                </p>
              </div>
            </StaggerItem>
          ))}
        </div>
      </div>
    </section>
  );
}
