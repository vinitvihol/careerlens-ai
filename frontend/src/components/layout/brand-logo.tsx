import Link from "next/link";

import { cn } from "cn";

interface BrandLogoProps {
  href?: string;
  compact?: boolean;
  className?: string;
}

export function BrandLogo({
  href = "/",
  compact = false,
  className,
}: BrandLogoProps) {
  return (
    <Link
      href={href}
      className={cn(
        "inline-flex items-center gap-2.5 text-foreground transition-opacity hover:opacity-90",
        className
      )}
    >
      <span className="flex size-8 items-center justify-center rounded-lg border border-primary/30 bg-primary/10 text-primary shadow-xs">
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
          className="text-primary"
        >
          <circle cx="11" cy="11" r="6.5" stroke="currentColor" strokeWidth="2" />
          <path
            d="M16 16L20.5 20.5"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <circle cx="11" cy="11" r="2.2" fill="currentColor" />
        </svg>
      </span>
      {!compact && (
        <span className="flex items-baseline gap-1.5 font-semibold tracking-tight">
          <span className="text-base text-foreground">CareerLens</span>
          <span className="rounded bg-primary/12 px-1.5 py-0.5 text-[11px] font-semibold tracking-wide text-primary">
            AI
          </span>
        </span>
      )}
    </Link>
  );
}
