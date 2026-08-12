"use client";

import * as React from "react";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { PIPELINE_STAGES, PIPELINE_STAGE_META, type JobFunnel, type PipelineStage } from "@/lib/types";

interface StageGateProps {
  funnel: JobFunnel;
  currentTab?: PipelineStage | null;
  onSelectStage?: (stage: PipelineStage) => void;
}

/** Returns the first stage with candidates that should be acted on next. */
export function nextActionStage(funnel: JobFunnel): PipelineStage | null {
  for (const stage of PIPELINE_STAGES) {
    if ((funnel.stages[stage] ?? 0) > 0 && stage !== "HIRED") {
      return stage;
    }
  }
  return null;
}

export function nextActionHint(funnel: JobFunnel): string {
  const next = nextActionStage(funnel);
  if (!next) return "No candidates in this job yet — run sourcing to get started.";
  const count = funnel.stages[next];
  switch (next) {
    case "SOURCED":
      return `${count} candidate${count === 1 ? "" : "s"} sourced — review and move them into Screening.`;
    case "SCREENING":
      return `${count} candidate${count === 1 ? "" : "s"} screened — send them to Outreach when ready.`;
    case "OUTREACH":
      return `${count} candidate${count === 1 ? "" : "s"} in outreach — draft and send LinkedIn messages.`;
    case "INTERVIEW":
      return `${count} candidate${count === 1 ? "" : "s"} interviewing — update status after each conversation.`;
    case "OFFER":
      return `${count} offer${count === 1 ? "" : "s"} outstanding — follow up to close the hire.`;
    default:
      return "";
  }
}

export function StageGate({ funnel, currentTab, onSelectStage }: StageGateProps) {
  const total = Math.max(funnel.total, 1);
  const next = nextActionStage(funnel);
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900">
      <div className="mb-3 flex items-center justify-between gap-3">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
          Pipeline · {funnel.total} candidates
        </span>
        {next && (
          <button
            type="button"
            onClick={() => onSelectStage?.(next)}
            className="inline-flex items-center gap-1 text-xs font-medium text-brand hover:underline dark:text-brand-light"
          >
            Next: {PIPELINE_STAGE_META[next].label}
            <ChevronRight className="h-3 w-3" />
          </button>
        )}
      </div>

      <div className="flex h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
        {PIPELINE_STAGES.map((stage) => {
          const count = funnel.stages[stage] ?? 0;
          if (count === 0) return null;
          return (
            <button
              key={stage}
              type="button"
              title={`${PIPELINE_STAGE_META[stage].label}: ${count}`}
              onClick={() => onSelectStage?.(stage)}
              className={cn("h-full transition-opacity hover:opacity-80", PIPELINE_STAGE_META[stage].bar)}
              style={{ width: `${(count / total) * 100}%` }}
            />
          );
        })}
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5">
        {PIPELINE_STAGES.map((stage) => {
          const count = funnel.stages[stage] ?? 0;
          const active = stage === currentTab;
          return (
            <button
              key={stage}
              type="button"
              onClick={() => onSelectStage?.(stage)}
              className={cn(
                "flex items-center gap-1.5 text-[11px] font-medium transition-colors",
                active ? "text-slate-900 dark:text-white" : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200",
              )}
            >
              <span className={cn("h-1.5 w-1.5 rounded-full", PIPELINE_STAGE_META[stage].dot)} />
              {PIPELINE_STAGE_META[stage].label}
              <span className="font-mono tabular-nums">{count}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
