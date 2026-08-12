"use client";

import * as React from "react";
import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { cn } from "@/lib/utils";

interface MetricCardProps {
  label: string;
  value: React.ReactNode;
  icon: React.ReactNode;
  accent: "brand" | "emerald" | "amber" | "blue";
  delta?: { text: string; positive?: boolean } | null;
  children?: React.ReactNode;
}

const accents = {
  brand: "text-brand dark:text-brand-light bg-brand-light/10",
  emerald: "text-emerald-600 bg-emerald-50 dark:text-emerald-400 dark:bg-emerald-500/10",
  amber: "text-amber-600 bg-amber-50 dark:text-amber-400 dark:bg-amber-500/10",
  blue: "text-blue-600 bg-blue-50 dark:text-blue-400 dark:bg-blue-500/10",
};

export function MetricCard({
  label,
  value,
  icon,
  accent = "brand",
  delta,
  children,
}: MetricCardProps) {
  const positive = delta?.positive ?? true;
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
            {label}
          </div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="font-mono text-[26px] font-semibold leading-none tabular-nums text-slate-900 dark:text-white">
              {value}
            </span>
            {delta && (
              <span
                className={cn(
                  "inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[11px] font-medium tabular-nums",
                  positive
                    ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400"
                    : "bg-red-50 text-red-700 dark:bg-red-500/10 dark:text-red-400",
                )}
              >
                {positive ? (
                  <ArrowUpRight className="h-3 w-3" />
                ) : (
                  <ArrowDownRight className="h-3 w-3" />
                )}
                {delta.text}
              </span>
            )}
          </div>
        </div>
        <div className={cn("flex h-9 w-9 shrink-0 items-center justify-center rounded-lg", accents[accent])}>
          {icon}
        </div>
      </div>
      {children}
    </div>
  );
}
