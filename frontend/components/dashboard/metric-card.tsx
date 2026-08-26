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
  brand: "text-accent bg-accent-soft",
  emerald: "text-emerald-600 bg-emerald-50 dark:text-emerald-400 dark:bg-emerald-500/10",
  amber: "text-amber-600 bg-amber-50 dark:text-amber-400 dark:bg-amber-500/10",
  blue: "text-accent bg-accent-soft",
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
    <div className="rounded-xl border border-line bg-surface p-4 shadow-card transition-shadow hover:shadow-card-hover">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="text-[13px] font-medium text-ink-soft">
            {label}
          </div>
          <div className="mt-1.5 flex items-baseline gap-2">
            <span className="text-[28px] font-semibold leading-none tracking-tight tabular-nums text-ink">
              {value}
            </span>
            {delta && (
              <span
                className={cn(
                  "inline-flex items-center gap-0.5 rounded-full px-1.5 py-0.5 text-[11px] font-semibold tabular-nums",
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
