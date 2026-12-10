"use client";

import { useEffect, useState } from "react";

import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";
import { cn } from "cn";
import { AnimatedNumber } from "./animated-number";

type ApertureSize = "sm" | "md" | "lg";
type ApertureVariant = "idle" | "ambient" | "scanning";

const SIZE_CLASSES: Record<ApertureSize, string> = {
  sm: "size-8",
  md: "size-12",
  lg: "size-16",
};

const CALIBRATION_ANGLES = [0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330];

export interface OpticalApertureProps {
  size?: ApertureSize;
  variant?: ApertureVariant;
  className?: string;
  label?: string;
}

export function OpticalAperture({
  size = "md",
  variant = "ambient",
  className,
  label,
}: OpticalApertureProps) {
  const animated = variant !== "idle";

  return (
    <svg
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      className={cn(SIZE_CLASSES[size], "shrink-0", className)}
    >
      {/* Fine outer calibration ticks */}
      <g stroke="var(--border-strong)" strokeWidth="1" opacity="0.75">
        {CALIBRATION_ANGLES.map((deg) => (
          <line
            key={deg}
            x1="32"
            y1="3"
            x2="32"
            y2={deg % 90 === 0 ? "7" : "5.5"}
            transform={`rotate(${deg} 32 32)`}
          />
        ))}
      </g>

      {/* Precision orbiting ring */}
      <circle
        cx="32"
        cy="32"
        r="22"
        stroke="var(--primary)"
        strokeWidth="1"
        strokeOpacity={variant === "scanning" ? "0.65" : "0.35"}
        strokeDasharray={variant === "scanning" ? "10 6" : "4 6"}
        className={animated ? "optical-aperture-orbit" : undefined}
        style={variant === "scanning" ? { animationDuration: "8s" } : undefined}
      />

      {/* Inner prism aperture triangle */}
      <path
        d="M32 15L47 42.5H17L32 15Z"
        stroke="var(--primary)"
        strokeWidth="1.6"
        strokeLinejoin="round"
        fill="var(--primary)"
        fillOpacity="0.06"
      />

      {/* Refracted cyan optical plane */}
      <path
        d="M32 15V33.5L47 42.5"
        stroke="var(--brand-cyan)"
        strokeWidth="1.3"
        strokeLinecap="round"
        strokeLinejoin="round"
        className={animated ? "optical-aperture-beam" : undefined}
      />

      {/* Centered focal aperture point */}
      <circle cx="32" cy="33.5" r="2.2" fill="var(--brand-cyan)" />
    </svg>
  );
}

export interface OpticalRingMeterProps {
  value: number;
  size?: number;
  strokeWidth?: number;
  label?: string;
  sublabel?: string;
  ariaLabel?: string;
  className?: string;
}

export function OpticalRingMeter({
  value,
  size = 112,
  strokeWidth = 6,
  label,
  sublabel,
  ariaLabel,
  className,
}: OpticalRingMeterProps) {
  const clamped = Number.isFinite(value)
    ? Math.max(0, Math.min(100, Math.round(value)))
    : 0;
  const reducedMotion = usePrefersReducedMotion();
  const [renderedPercent, setRenderedPercent] = useState(
    reducedMotion ? clamped : 0
  );

  useEffect(() => {
    if (reducedMotion) return;
    const raf = window.requestAnimationFrame(() => {
      setRenderedPercent(clamped);
    });
    return () => window.cancelAnimationFrame(raf);
  }, [clamped, reducedMotion]);

  const effectivePercent = reducedMotion ? clamped : renderedPercent;
  const radius = Math.max(8, (size - strokeWidth * 2 - 12) / 2);
  const center = size / 2;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - effectivePercent / 100);

  return (
    <div
      role="progressbar"
      aria-valuenow={clamped}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={ariaLabel ?? label ?? "Coverage meter"}
      className={cn("inline-flex flex-col items-center gap-2", className)}
    >
      <div className="relative flex items-center justify-center" style={{ width: size, height: size }}>
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          className="overflow-visible"
          aria-hidden="true"
        >
          {/* Outer cardinal calibration marks */}
          <g stroke="var(--border-strong)" strokeWidth="1" opacity="0.7">
            {[0, 90, 180, 270].map((deg) => (
              <line
                key={deg}
                x1={center}
                y1={1.5}
                x2={center}
                y2={4.5}
                transform={`rotate(${deg} ${center} ${center})`}
              />
            ))}
          </g>

          {/* Base track */}
          <circle
            cx={center}
            cy={center}
            r={radius}
            fill="none"
            stroke="var(--border)"
            strokeWidth={strokeWidth}
          />

          {/* Active optical arc */}
          <circle
            cx={center}
            cy={center}
            r={radius}
            fill="none"
            stroke="var(--primary)"
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            transform={`rotate(-90 ${center} ${center})`}
            style={
              reducedMotion
                ? undefined
                : { transition: "stroke-dashoffset 600ms var(--ease-optical)" }
            }
          />
        </svg>

        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
          <AnimatedNumber
            value={clamped}
            format={(n) => `${n}%`}
            className="font-heading text-xl font-semibold tracking-tight text-foreground"
          />
          {sublabel && (
            <span className="mt-0.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
              {sublabel}
            </span>
          )}
        </div>
      </div>

      {label && (
        <span className="text-xs font-medium text-muted-foreground">{label}</span>
      )}
    </div>
  );
}
