"use client";

import { useEffect, useRef, useState } from "react";

import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";
import { cn } from "cn";

interface AnimatedNumberProps {
  value: number;
  durationMs?: number;
  format?: (n: number) => string;
  className?: string;
}

export function AnimatedNumber({
  value,
  durationMs = 460,
  format,
  className,
}: AnimatedNumberProps) {
  const targetValue = Number.isFinite(value) ? value : 0;
  const reducedMotion = usePrefersReducedMotion();
  const previousRef = useRef<number>(targetValue);
  const [displayValue, setDisplayValue] = useState<number>(targetValue);

  useEffect(() => {
    if (reducedMotion || durationMs <= 0) {
      previousRef.current = targetValue;
      return;
    }

    const fromValue = previousRef.current;
    if (fromValue === targetValue) {
      return;
    }

    let rafId = 0;
    let startTime: number | null = null;

    const tick = (now: number) => {
      if (startTime === null) {
        startTime = now;
      }
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / durationMs, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      const next = fromValue + (targetValue - fromValue) * eased;

      setDisplayValue(progress >= 1 ? targetValue : next);

      if (progress < 1) {
        rafId = window.requestAnimationFrame(tick);
      } else {
        previousRef.current = targetValue;
      }
    };

    rafId = window.requestAnimationFrame(tick);

    return () => {
      window.cancelAnimationFrame(rafId);
      previousRef.current = targetValue;
    };
  }, [targetValue, durationMs, reducedMotion]);

  const renderedNumber = reducedMotion ? targetValue : displayValue;
  const formatted = format
    ? format(Math.round(renderedNumber))
    : String(Math.round(renderedNumber));

  return <span className={cn("tabular-nums", className)}>{formatted}</span>;
}
