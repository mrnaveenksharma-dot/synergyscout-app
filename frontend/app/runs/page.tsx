"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Loader2, Zap } from "lucide-react";
import { fetchJobs } from "@/lib/api";
import { cn } from "@/lib/utils";
import { JOB_STATUS_META } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAppStore } from "@/stores/app";

const toneMap: Record<string, "slate" | "emerald" | "amber" | "blue" | "red"> = {
  slate: "slate",
  emerald: "emerald",
  amber: "amber",
  blue: "blue",
  red: "red",
};

export default function RunsPage() {
  const setNewJobDialogOpen = useAppStore((s) => s.setNewJobDialogOpen);
  const { data, isLoading } = useQuery({
    queryKey: ["jobs"],
    queryFn: () => fetchJobs(50, 0),
  });
  const jobs = data?.items ?? [];
  const active = jobs.filter((j) =>
    ["QUEUED", "PARSING", "SOURCING"].includes(j.status),
  );

  return (
    <div className="mx-auto max-w-5xl px-6 py-8">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Sourcing runs
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            {active.length} active · every run the AI agent performs is tracked here.
          </p>
        </div>
        <Button onClick={() => setNewJobDialogOpen(true)}>
          <Zap className="h-4 w-4" />
          New run
        </Button>
      </div>

      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900">
        {isLoading && (
          <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-400">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading runs…
          </div>
        )}
        {!isLoading && jobs.length === 0 && (
          <div className="flex flex-col items-center gap-3 px-4 py-16 text-center">
            <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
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
        {!isLoading && jobs.length > 0 && (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left dark:border-slate-800">
                <th className="px-5 py-3 text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                  Run / job
                </th>
                <th className="px-5 py-3 text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                  Status
                </th>
                <th className="hidden px-5 py-3 text-xs font-semibold uppercase tracking-wider text-slate-400 sm:table-cell dark:text-slate-500">
                  Progress
                </th>
                <th className="px-5 py-3 text-right text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                  Candidates
                </th>
                <th className="hidden px-5 py-3 text-right text-xs font-semibold uppercase tracking-wider text-slate-400 md:table-cell dark:text-slate-500">
                  Started
                </th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => {
                const meta = JOB_STATUS_META[job.status];
                return (
                  <tr
                    key={job.id}
                    className="border-b border-slate-100 transition-colors last:border-0 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/40"
                  >
                    <td className="px-5 py-3.5">
                      <Link
                        href={`/jobs/${job.id}`}
                        className="font-medium text-slate-900 hover:text-brand dark:text-slate-100 dark:hover:text-brand-light"
                      >
                        {job.title}
                      </Link>
                      <div className="mt-0.5 font-mono text-xs text-slate-400">
                        {job.id}
                      </div>
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge tone={toneMap[meta.color]}>{meta.label}</Badge>
                    </td>
                    <td className="hidden px-5 py-3.5 sm:table-cell">
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-32 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                          <div
                            className={cn(
                              "h-full rounded-full bg-gradient-to-r from-brand-light to-emerald-500 transition-all",
                            )}
                            style={{ width: `${job.progress}%` }}
                          />
                        </div>
                        <span className="font-mono text-xs tabular-nums text-slate-500 dark:text-slate-400">
                          {job.progress}%
                        </span>
                      </div>
                    </td>
                    <td className="px-5 py-3.5 text-right font-mono tabular-nums text-slate-700 dark:text-slate-200">
                      {job.candidate_count ?? "—"}
                    </td>
                    <td className="hidden px-5 py-3.5 text-right font-mono text-xs text-slate-400 md:table-cell">
                      {new Date(job.created_at).toLocaleString("en-US", {
                        month: "short",
                        day: "numeric",
                        hour: "numeric",
                        minute: "2-digit",
                      })}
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
