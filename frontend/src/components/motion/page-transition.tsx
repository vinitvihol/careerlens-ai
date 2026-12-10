"use client";

import type { ReactNode } from "react";
import { usePathname } from "next/navigation";

import { cn } from "cn";

interface PageTransitionProps {
  routeKey?: string;
  children: ReactNode;
  className?: string;
}

export function PageTransition({
  routeKey,
  children,
  className,
}: PageTransitionProps) {
  const pathname = usePathname();
  const effectiveKey = routeKey ?? pathname;

  return (
    <div key={effectiveKey} className={cn("optical-page-enter", className)}>
      {children}
    </div>
  );
}
