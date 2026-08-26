"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Loader2, Zap } from "lucide-react";
import { fetchSourcingRuns } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAppStore } from "@/stores/app";
import type { SourcingRunStatus } from "@/lib/types";

const STATUS_META: Record<
  SourcingRunStatus,
  { label: string; tone: "slate" | "emerald" | "amber" | "blue" | "red" }
> = {
  RUNNING: { label: "Running", tone: "blue" },
  COMPLETE: { label: "Complete", tone: "emerald" },
  COMPLETE_UNDER_TARGET: { label: "Under target", tone: "amber" },
  FAILED: { label: "Failed", tone: "red" },
};

function formatWhen(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export default function RunsPage() {
  const setNewJobDialogOpen = useAppStore((s) => s.setNewJobDialogOpen);
  const { data, isLoading } = useQuery({
    queryKey: ["sourcing-runs"],
    queryFn: () => fetchSourcingRuns(50),
    refetchInterval: 8000,
  });
  const runs = data?.items ?? [];
  const active = runs.filter((r) => r.status === "RUNNING");

  return (
    <div className="mx-auto w-full max-w-[1600px] px-6 py-5">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">
            Sourcing runs
          </h1>
          <p className="mt-1 text-sm text-ink-soft">
            {active.length} running · each run records what it found and what it cost.
          </p>
        </div>
        <Button onClick={() => setNewJobDialogOpen(true)}>
          <Zap className="h-4 w-4" />
          New run
        </Button>
      </div>

      <div className="overflow-hidden rounded-lg border border-line bg-surface shadow-card dark:border-line dark:bg-surface">
        {isLoading && (
          <div className="flex items-center justify-center gap-2 py-16 text-sm text-muted">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading runs…
          </div>
        )}
        {!isLoading && runs.length === 0 && (
          <div className="flex flex-col items-center gap-3 px-4 py-16 text-center">
            <p className="text-sm font-medium text-ink-soft">
              No sourcing runs yet
            </p>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setNewJobDialogOpen(true)}
            >
              Kick off the first run
            </Button>
          </div>
        )}
        {!isLoading && runs.length > 0 && (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line text-left dark:border-line">
                <th className="px-5 py-3 text-xs font-semibold uppercase tracking-wider text-muted">
                  Job
                </th>
                <th className="px-5 py-3 text-xs font-semibold uppercase tracking-wider text-muted">
                  Status
                </th>
                <th className="hidden px-5 py-3 text-right text-xs font-semibold uppercase tracking-wider text-muted sm:table-cell dark:text-ink-soft">
                  New
                </th>
                <th className="hidden px-5 py-3 text-right text-xs font-semibold uppercase tracking-wider text-muted sm:table-cell dark:text-ink-soft">
                  From pool
                </th>
                <th className="hidden px-5 py-3 text-right text-xs font-semibold uppercase tracking-wider text-muted md:table-cell dark:text-ink-soft">
                  URLs seen
                </th>
                <th className="px-5 py-3 text-right text-xs font-semibold uppercase tracking-wider text-muted">
                  Started
                </th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => {
                const meta = STATUS_META[run.status] ?? STATUS_META.RUNNING;
                return (
                  <tr
                    key={run.id}
                    className="border-b border-line transition-colors last:border-0 hover:bg-canvas dark:border-line dark:hover:bg-canvas/40"
                  >
                    <td className="px-5 py-3.5">
                      <Link
                        href={`/jobs/${run.job_id}`}
                        className="font-medium text-ink hover:text-accent dark:text-muted dark:hover:text-accent"
                      >
                        {run.job_title}
                      </Link>
                      <div className="mt-0.5 text-xs text-muted">
                        {run.trigger === "SCHEDULED" ? "Scheduled" : "Manual"}
                      </div>
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge tone={meta.tone}>{meta.label}</Badge>
                    </td>
                    <td className="hidden px-5 py-3.5 text-right font-mono tabular-nums text-ink-soft sm:table-cell dark:text-muted">
                      {run.new_candidates}
                    </td>
                    <td className="hidden px-5 py-3.5 text-right font-mono tabular-nums text-ink-soft sm:table-cell dark:text-muted">
                      {run.internal_pool_hits || "—"}
                    </td>
                    <td className="hidden px-5 py-3.5 text-right font-mono tabular-nums text-ink-soft md:table-cell dark:text-muted">
                      {run.urls_seen}
                    </td>
                    <td className="px-5 py-3.5 text-right font-mono text-xs text-muted">
                      {formatWhen(run.started_at)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
