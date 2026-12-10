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
        "group inline-flex items-center gap-2.5 rounded-md text-foreground transition-opacity hover:opacity-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60",
        className
      )}
    >
      <span className="flex size-8 items-center justify-center rounded-lg border border-border-strong bg-surface-2 text-primary transition-colors duration-150 group-hover:border-primary/45">
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
          className="transition-transform duration-200 group-hover:scale-[1.04]"
        >
          {/* Outer optical aperture triangle */}
          <path
            d="M12 3L20.5 18.5H3.5L12 3Z"
            stroke="currentColor"
            strokeWidth="1.75"
            strokeLinejoin="round"
          />
          {/* Inner refracted plane */}
          <path
            d="M12 3V13.5L20.5 18.5"
            stroke="var(--brand-cyan)"
            strokeWidth="1.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="12" cy="13.5" r="1.6" fill="currentColor" />
        </svg>
      </span>
      {!compact && (
        <span className="flex items-baseline gap-1.5 font-heading font-semibold tracking-tight">
          <span className="text-[15px] text-foreground">CareerLens</span>
          <span className="rounded border border-primary/30 bg-primary/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold tracking-wider text-primary">
            AI
          </span>
        </span>
      )}
    </Link>
  );
}
