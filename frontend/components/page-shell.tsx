"use client";

import * as React from "react";
import Link from "next/link";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

export interface Crumb {
  label: string;
  href?: string;
}

/**
 * Ashby-style page shell: a light content area that fills the viewport width,
 * with an optional breadcrumb row and a header block (title + actions).
 */
export function PageShell({
  breadcrumbs,
  title,
  subtitle,
  actions,
  children,
  className,
}: {
  breadcrumbs?: Crumb[];
  title?: React.ReactNode;
  subtitle?: React.ReactNode;
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className="min-h-full w-full">
      <div className={cn("mx-auto w-full max-w-[1600px] px-6 py-5", className)}>
        {breadcrumbs && breadcrumbs.length > 0 && (
          <nav className="mb-3 flex items-center gap-1.5 text-[13px] text-muted">
            {breadcrumbs.map((c, i) => {
              const last = i === breadcrumbs.length - 1;
              return (
                <React.Fragment key={`${c.label}-${i}`}>
                  {c.href && !last ? (
                    <Link href={c.href} className="transition-colors hover:text-ink">
                      {c.label}
                    </Link>
                  ) : (
                    <span className={cn(last && "font-medium text-ink-soft")}>{c.label}</span>
                  )}
                  {!last && <ChevronRight className="h-3.5 w-3.5 text-muted/60" />}
                </React.Fragment>
              );
            })}
          </nav>
        )}

        {(title || actions) && (
          <div className="mb-5 flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0">
              {title && (
                <h1 className="font-serif text-[28px] font-medium leading-tight tracking-tight text-ink">{title}</h1>
              )}
              {subtitle && <p className="mt-1.5 text-[13.5px] text-ink-2">{subtitle}</p>}
            </div>
            {actions && <div className="flex items-center gap-2.5">{actions}</div>}
          </div>
        )}

        {children}
      </div>
    </div>
  );
}
