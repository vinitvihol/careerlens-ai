import { Briefcase, CheckCircle2 } from "lucide-react";

function ParserCoverageSampleCard({ className }: { className?: string }) {
  return (
    <div
      className={className}
      aria-label="Illustrative sample extraction coverage preview"
    >
      <div className="border-b border-border/80 px-3.5 py-2">
        <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
          Coverage · Sample Preview
        </p>
      </div>
      <div className="px-3.5 py-3">
        <div className="flex items-baseline gap-1.5">
          <span className="font-mono text-2xl font-semibold tracking-tight text-foreground">
            8/9
          </span>
          <span className="font-mono text-xs text-muted-foreground">fields</span>
        </div>
        <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-surface-3">
          <div className="h-full w-[89%] rounded-full bg-primary" />
        </div>
        <p className="mt-2 text-[11px] text-muted-foreground">
          PyMuPDF parser demo · Illustrative
        </p>
      </div>
    </div>
  );
}

function ExtractedSkillsSampleCard({ className }: { className?: string }) {
  return (
    <div
      className={className}
      aria-label="Illustrative sample extracted skills preview"
    >
      <div className="border-b border-border/80 px-3.5 py-2">
        <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
          Parsed Skills · Sample
        </p>
      </div>
      <div className="space-y-1.5 px-3.5 py-2.5">
        {["Python", "FastAPI", "PostgreSQL", "TypeScript"].map((skill) => (
          <div key={skill} className="flex items-center gap-1.5">
            <CheckCircle2 className="size-3 shrink-0 text-[var(--brand-cyan)]" />
            <span className="text-[11px] font-medium text-foreground">{skill}</span>
          </div>
        ))}
        <p className="pt-1 font-mono text-[10px] text-muted-foreground">
          Sample fixture · Not live
        </p>
      </div>
    </div>
  );
}

function RoleDossierSampleCard({ className }: { className?: string }) {
  return (
    <div
      className={className}
      aria-label="Illustrative sample job discovery dossier preview"
    >
      <div className="border-b border-border/80 px-3.5 py-2">
        <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
          Job Catalog · Sample
        </p>
      </div>
      <div className="px-3.5 py-2.5">
        <div className="flex items-center justify-between gap-2">
          <span className="truncate font-heading text-xs font-semibold text-foreground">
            Backend Engineer
          </span>
          <span className="inline-flex items-center gap-1 rounded border border-primary/35 bg-primary/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-primary">
            <Briefcase className="size-2.5" />
            PG 18
          </span>
        </div>
        <p className="mt-1 text-[11px] text-muted-foreground">
          Remote · Indexed role sample
        </p>
        <div className="mt-2 flex gap-1">
          {["Python", "SQL", "Docker"].map((tag) => (
            <span
              key={tag}
              className="rounded border border-border bg-surface-2 px-1.5 py-0.5 font-mono text-[9px] text-foreground/85"
            >
              {tag}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

export function HeroTelemetryCards() {
  return (
    <div className="hidden sm:block">
      <ParserCoverageSampleCard className="animate-float-card surface-optical absolute left-2 top-8 z-10 w-48 overflow-hidden rounded-xl border border-border-strong/85 bg-card/95 shadow-lg shadow-black/15 backdrop-blur-md dark:shadow-black/60 lg:-left-5" />
      <ExtractedSkillsSampleCard className="animate-float-card-delayed surface-optical absolute right-2 top-16 z-10 w-44 overflow-hidden rounded-xl border border-border-strong/85 bg-card/95 shadow-lg shadow-black/15 backdrop-blur-md dark:shadow-black/60 lg:-right-4" />
      <RoleDossierSampleCard className="animate-float-card surface-optical absolute bottom-5 right-2 z-10 w-52 overflow-hidden rounded-xl border border-border-strong/85 bg-card/95 shadow-lg shadow-black/15 backdrop-blur-md dark:shadow-black/60" />
    </div>
  );
}

export function HeroTelemetryMobileStrip() {
  return (
    <div className="mt-3 grid grid-cols-1 gap-2.5 sm:hidden">
      <ParserCoverageSampleCard className="overflow-hidden rounded-xl border border-border-strong bg-surface-2/85" />
      <div className="grid grid-cols-2 gap-2.5">
        <ExtractedSkillsSampleCard className="overflow-hidden rounded-xl border border-border-strong bg-surface-2/85" />
        <RoleDossierSampleCard className="overflow-hidden rounded-xl border border-border-strong bg-surface-2/85" />
      </div>
    </div>
  );
}
