"use client";

import { useEffect, useRef, type CSSProperties, type ReactNode } from "react";

import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";
import { cn } from "cn";

export interface RevealProps {
  children: ReactNode;
  className?: string;
  delayMs?: number;
  distance?: "sm" | "md";
  immediate?: boolean;
}

export function Reveal({
  children,
  className,
  delayMs = 0,
  distance = "md",
  immediate = false,
}: RevealProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const reducedMotion = usePrefersReducedMotion();

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    if (reducedMotion) {
      delete el.dataset.reveal;
      return;
    }

    const rect = el.getBoundingClientRect();
    const isNearViewport = rect.top < window.innerHeight * 0.95;

    if (immediate || isNearViewport) {
      el.dataset.reveal = "enter";
      return;
    }

    if (typeof IntersectionObserver === "undefined") {
      delete el.dataset.reveal;
      return;
    }

    el.dataset.reveal = "waiting";

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            el.dataset.reveal = "visible";
            observer.disconnect();
            break;
          }
        }
      },
      {
        threshold: 0.08,
        rootMargin: "0px 0px -20px 0px",
      }
    );

    observer.observe(el);

    const failsafeTimer = window.setTimeout(() => {
      if (el.dataset.reveal === "waiting") {
        el.dataset.reveal = "visible";
        observer.disconnect();
      }
    }, 1500);

    return () => {
      window.clearTimeout(failsafeTimer);
      observer.disconnect();
    };
  }, [immediate, reducedMotion]);

  const revealStyle = {
    "--reveal-delay": `${delayMs}ms`,
    "--reveal-y": distance === "sm" ? "8px" : "14px",
  } as CSSProperties;

  return (
    <div ref={containerRef} style={revealStyle} className={cn(className)}>
      {children}
    </div>
  );
}

export interface StaggerItemProps extends Omit<RevealProps, "delayMs"> {
  index: number;
  stepMs?: number;
  maxDelayMs?: number;
}

export function StaggerItem({
  index,
  stepMs = 35,
  maxDelayMs = 240,
  ...props
}: StaggerItemProps) {
  const clampedDelay = Math.min(Math.max(0, index) * stepMs, maxDelayMs);
  return <Reveal delayMs={clampedDelay} {...props} />;
}
