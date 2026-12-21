"use client";

import * as React from "react";
import Link from "next/link";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

export interface Crumb { label: string; href?: string; }

export function PageShell({ breadcrumbs, title, subtitle, actions, children, className }: {
  breadcrumbs?: Crumb[];
  title?: React.ReactNode;
  subtitle?: React.ReactNode;
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className="min-h-full w-full">
      <div className={cn("mx-auto w-full max-w-[1680px] px-5 py-7 md:px-8 md:py-8", className)}>
        {breadcrumbs && breadcrumbs.length > 0 && (
          <nav className="mb-4 flex items-center gap-2 text-[11px] font-medium tracking-wide text-muted">
            {breadcrumbs.map((c, i) => {
              const last = i === breadcrumbs.length - 1;
              return <React.Fragment key={`${c.label}-${i}`}>
                {c.href && !last ? <Link href={c.href} className="transition-colors hover:text-accent">{c.label}</Link> : <span className={cn(last && "font-semibold text-ink")}>{c.label}</span>}
                {!last && <ChevronRight className="h-3 w-3 text-muted/60" />}
              </React.Fragment>;
            })}
          </nav>
        )}
        {(title || actions) && (
          <div className="mb-7 flex flex-wrap items-end justify-between gap-4 border-b border-line pb-6">
            <div className="min-w-0">
              {title && <h1 className="text-[30px] font-semibold leading-tight tracking-[-.035em] text-ink md:text-[34px]">{title}</h1>}
              {subtitle && <p className="mt-2 max-w-2xl text-[13px] leading-6 text-ink-2">{subtitle}</p>}
            </div>
            {actions && <div className="flex items-center gap-2.5">{actions}</div>}
          </div>
        )}
        {children}
      </div>
    </div>
  );
}
