"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Loader2,
  TerminalSquare,
  XCircle,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { fetchSourcingStatus } from "@/lib/api";
import { SOURCING_STAGES, type JobStatus } from "@/lib/types";
import { Progress } from "./ui/progress";
import { Badge } from "./ui/badge";

const ACTIVE: JobStatus[] = ["QUEUED", "PARSING", "SOURCING"];

function stageFromProgress(progress: number, status: JobStatus): number {
  if (status === "COMPLETE") return SOURCING_STAGES.length;
  if (progress >= 100) return SOURCING_STAGES.length;
  const idx = Math.min(
    SOURCING_STAGES.length - 1,
    Math.floor((progress / 100) * SOURCING_STAGES.length),
  );
  return status === "QUEUED" ? 0 : idx;
}

interface SourcingTerminalProps {
  jobId: string;
}

export function SourcingTerminal({ jobId }: SourcingTerminalProps) {
  const [collapsed, setCollapsed] = React.useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["sourcing-status", jobId],
    queryFn: () => fetchSourcingStatus(jobId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && ACTIVE.includes(status) ? 2000 : false;
    },
  });

  if (isLoading || !data) {
    return (
      <div className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-4 py-3 text-xs font-mono text-slate-400">
        <Loader2 className="h-4 w-4 animate-spin" />
        Connecting to sourcing engine…
      </div>
    );
  }

  const isActive = ACTIVE.includes(data.status);
  const completed = stageFromProgress(data.progress, data.status);
  const failed = data.status === "FAILED";

  return (
    <div className="overflow-hidden rounded-lg border border-slate-800 bg-[#0B132B] font-mono text-[12px] shadow-card dark:border-slate-700/60">
      <button
        type="button"
        onClick={() => setCollapsed((v) => !v)}
        className="flex w-full items-center gap-2 border-b border-slate-800/80 bg-slate-900/60 px-4 py-2 text-left text-slate-300 transition-colors hover:bg-slate-800/60"
      >
        {collapsed ? (
          <ChevronRight className="h-4 w-4 text-slate-500" />
        ) : (
          <ChevronDown className="h-4 w-4 text-slate-500" />
        )}
        <TerminalSquare className="h-4 w-4 text-cyan-400" />
        <span className="font-semibold text-slate-200">Sourcing Terminal</span>
        <Badge
          tone={failed ? "red" : data.status === "COMPLETE" ? "emerald" : "blue"}
          className="ml-2 font-mono"
        >
          {failed
            ? "FAILED"
            : data.status === "COMPLETE"
              ? "COMPLETE"
              : data.status}
        </Badge>
        <span className="ml-auto font-mono text-slate-400">
          progress: {Math.round(data.progress)}%
        </span>
      </button>

      {!collapsed && (
        <div className="space-y-3 p-4">
          <div>
            <div className="mb-1 flex items-center justify-between text-[11px] text-slate-400">
              <span>
                {failed
                  ? "pipeline failed"
                  : data.status === "COMPLETE"
                    ? "pipeline complete"
                    : `sourcing… ${Math.round(data.progress)}%`}
              </span>
              <span className="tabular-nums text-cyan-400">
                {data.candidates_found} candidates found
              </span>
            </div>
            <Progress
              value={data.progress}
              className={cn(
                "h-1.5",
                failed && "bg-red-500/20 [&>div]:bg-red-500",
              )}
            />
          </div>

          <div className="space-y-0.5">
            {SOURCING_STAGES.map((stage, i) => {
              const done = i < completed;
              const current = !failed && i === completed && isActive;
              return (
                <div
                  key={stage}
                  className={cn(
                    "flex items-center gap-2 py-0.5 transition-opacity",
                    !done && !current && !failed && "opacity-40",
                    failed && i >= completed && "opacity-40",
                  )}
                >
                  {done || (failed && i < completed) ? (
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                  ) : current ? (
                    <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-cyan-400" />
                  ) : (
                    <span className="w-3.5 shrink-0 text-center text-slate-500">
                      •
                    </span>
                  )}
                  <span
                    className={cn(
                      done && "text-emerald-300",
                      current && "text-cyan-300",
                      failed && i === completed && "text-red-400",
                    )}
                  >
                    {stage}
                  </span>
                  {current && (
                    <span className="terminal-cursor ml-1 inline-block h-3 w-1.5 bg-cyan-400" />
                  )}
                  {i === completed && failed && (
                    <span className="text-red-400">— failed</span>
                  )}
                </div>
              );
            })}
          </div>

          {data.status === "COMPLETE" && (
            <div className="flex items-center gap-2 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-emerald-400">
              <CheckCircle2 className="h-4 w-4" />
              COMPLETE — {data.candidates_found} candidates shortlisted
            </div>
          )}

          {failed && (
            <div className="flex items-center gap-2 rounded-md border border-red-500/30 bg-red-500/10 px-3 py-2 text-red-400">
              <XCircle className="h-4 w-4" />
              {data.error_message ?? "Sourcing pipeline failed"}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
