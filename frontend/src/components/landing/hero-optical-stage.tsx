"use client";

import { useEffect, useRef } from "react";

import {
  HeroTelemetryCards,
  HeroTelemetryMobileStrip,
} from "@/components/landing/hero-telemetry";
import { PrismArtwork } from "@/components/landing/prism-artwork";
import { OpticalAperture } from "@/components/motion";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";

export function HeroOpticalStage() {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const sheenRef = useRef<HTMLDivElement | null>(null);
  const reducedMotion = usePrefersReducedMotion();

  useEffect(() => {
    const stage = stageRef.current;
    const sheen = sheenRef.current;
    if (!stage || !sheen || reducedMotion) return;

    if (
      typeof window === "undefined" ||
      typeof window.matchMedia !== "function" ||
      !window.matchMedia("(hover: hover) and (pointer: fine)").matches
    ) {
      return;
    }

    let rafId = 0;

    const handleMove = (event: PointerEvent) => {
      if (event.pointerType !== "mouse") return;
      const rect = stage.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;

      const normX = (event.clientX - rect.left) / rect.width - 0.5;
      const normY = (event.clientY - rect.top) / rect.height - 0.5;
      const offsetX = Math.max(-4, Math.min(4, normX * 8));
      const offsetY = Math.max(-4, Math.min(4, normY * 8));

      window.cancelAnimationFrame(rafId);
      rafId = window.requestAnimationFrame(() => {
        sheen.style.transform = `translate3d(${offsetX.toFixed(2)}px, ${offsetY.toFixed(2)}px, 0)`;
      });
    };

    const handleLeave = () => {
      window.cancelAnimationFrame(rafId);
      sheen.style.transform = "translate3d(0px, 0px, 0)";
    };

    stage.addEventListener("pointermove", handleMove, { passive: true });
    stage.addEventListener("pointerleave", handleLeave, { passive: true });

    return () => {
      window.cancelAnimationFrame(rafId);
      stage.removeEventListener("pointermove", handleMove);
      stage.removeEventListener("pointerleave", handleLeave);
    };
  }, [reducedMotion]);

  return (
    <div
      ref={stageRef}
      className="surface-optical relative mx-auto max-w-[540px] rounded-2xl border border-border-strong bg-card p-3 shadow-xl shadow-black/10 dark:shadow-black/65 sm:p-4"
    >
      {/* Subtle top-right Optical Calibration mark */}
      <div className="mb-2 flex items-center justify-between px-1">
        <span className="inline-flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
          <OpticalAperture size="sm" variant="ambient" className="size-5" />
          Optical Prism · Illustrative Stage
        </span>
        <span className="rounded border border-border-strong bg-surface-2 px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
          Sample Telemetry
        </span>
      </div>

      {/* Inner theme-adaptive stage */}
      <div className="relative rounded-xl border border-border bg-surface-2/55 p-2 sm:p-3">
        {/* Specular pointer sheen (desktop fine-pointer only) */}
        <div
          ref={sheenRef}
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 rounded-xl opacity-60 transition-transform duration-300 ease-out"
          style={{
            background:
              "radial-gradient(360px circle at 50% 34%, color-mix(in srgb, var(--primary) 11%, transparent), transparent 70%)",
          }}
        />

        <HeroTelemetryCards />
        <PrismArtwork className="relative z-[1] w-full" />
      </div>

      <HeroTelemetryMobileStrip />
    </div>
  );
}
