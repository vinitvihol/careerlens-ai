import { CheckCircle2, TrendingUp } from "lucide-react";

/** Floating telemetry overlay cards that sit on top of the prism artwork */
export function HeroTelemetryCards() {
  return (
    <>
      {/* ── Resume Score card — top-left of artwork ── */}
      <div
        className="animate-float-card absolute -left-6 top-8 z-10 w-48 overflow-hidden rounded-lg border border-white/[0.08] bg-[#0b1120]/90 shadow-xl shadow-black/60 backdrop-blur-md sm:w-52"
        aria-label="Sample resume score demonstration"
      >
        <div className="border-b border-white/[0.07] px-3.5 py-2.5">
          <p className="text-label text-[10px] text-[#64748b]">Resume Score · Sample</p>
        </div>
        <div className="px-3.5 py-3">
          <div className="flex items-baseline gap-1.5">
            <span className="font-mono text-3xl font-semibold tracking-tight text-white">84</span>
            <span className="text-xs text-[#475569]">/ 100</span>
          </div>
          {/* Score bar */}
          <div className="mt-2.5 h-1 w-full overflow-hidden rounded-full bg-white/[0.07]">
            <div className="h-full w-[84%] rounded-full bg-[#3b82f6]" />
          </div>
          <p className="mt-2 text-[11px] text-[#64748b]">+6 pts vs baseline · Demo</p>
        </div>
      </div>

      {/* ── Extracted Skills card — right side ── */}
      <div
        className="animate-float-card-delayed absolute -right-4 top-20 z-10 w-44 overflow-hidden rounded-lg border border-white/[0.08] bg-[#0b1120]/90 shadow-xl shadow-black/60 backdrop-blur-md sm:w-48"
        aria-label="Sample extracted skills demonstration"
      >
        <div className="border-b border-white/[0.07] px-3 py-2">
          <p className="text-label text-[10px] text-[#64748b]">Extracted Skills</p>
        </div>
        <div className="space-y-1.5 px-3 py-2.5">
          {["Python", "FastAPI", "TypeScript", "Scikit-learn"].map((skill) => (
            <div key={skill} className="flex items-center gap-1.5">
              <CheckCircle2 className="size-3 shrink-0 text-[#22d3ee]" />
              <span className="text-[11px] text-[#cbd5e1]">{skill}</span>
            </div>
          ))}
          <p className="pt-1 text-[10px] text-[#475569]">18 skills total · Demo</p>
        </div>
      </div>

      {/* ── Job Fit card — bottom-right ── */}
      <div
        className="animate-float-card absolute -right-2 bottom-10 z-10 w-44 overflow-hidden rounded-lg border border-white/[0.08] bg-[#0b1120]/90 shadow-xl shadow-black/60 backdrop-blur-md sm:w-48"
        aria-label="Sample job compatibility demonstration"
      >
        <div className="border-b border-white/[0.07] px-3 py-2">
          <p className="text-label text-[10px] text-[#64748b]">Top Role Match · Sample</p>
        </div>
        <div className="px-3 py-2.5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#e2e8f0]">ML Engineer</span>
            <div className="flex items-center gap-1 rounded bg-[#3b82f6]/15 px-1.5 py-0.5">
              <TrendingUp className="size-2.5 text-[#3b82f6]" />
              <span className="font-mono text-[11px] font-semibold text-[#3b82f6]">91%</span>
            </div>
          </div>
          <p className="mt-1 text-[11px] text-[#475569]">Northstar Labs · Demo</p>
          <div className="mt-2 h-0.5 w-full overflow-hidden rounded-full bg-white/[0.07]">
            <div className="h-full w-[91%] rounded-full bg-gradient-to-r from-[#3b82f6] to-[#22d3ee]" />
          </div>
        </div>
      </div>
    </>
  );
}
