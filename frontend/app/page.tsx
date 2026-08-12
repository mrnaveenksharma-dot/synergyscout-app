"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowUpRight,
  Briefcase,
  CheckCircle2,
  Loader2,
  MailCheck,
  Plus,
  RefreshCcw,
  Send,
  Zap,
} from "lucide-react";
import { fetchDashboardOverview, fetchConnectionStatus } from "@/lib/api";
import { pushToast } from "@/stores/toast";
import { useAppStore } from "@/stores/app";
import { MetricCard } from "@/components/dashboard/metric-card";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { JOB_STATUS_META } from "@/lib/types";
import { PIPELINE_STAGES, PIPELINE_STAGE_META } from "@/lib/types";

const toneChip: Record<string, string> = {
  red: "border-red-200 bg-red-50 text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-400",
  blue: "border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-400",
  amber: "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-400",
  green: "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400",
};

const toneDot: Record<string, string> = {
  red: "bg-red-500",
  blue: "bg-blue-500",
  amber: "bg-amber-500",
  green: "bg-emerald-500",
};

export default function DashboardPage() {
  const setNewJobDialogOpen = useAppStore((s) => s.setNewJobDialogOpen);

  const { data: overview, refetch: refetchOverview } = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: fetchDashboardOverview,
  });

  const { data: connStatus } = useQuery({
    queryKey: ["connection-status"],
    queryFn: fetchConnectionStatus,
    staleTime: 60_000,
  });

  const totals = overview?.totals;
  const funnelTotal = totals?.candidates ?? 0;

  const providerIssues = connStatus
    ? Object.entries(connStatus.checks).filter(([, c]) => c.configured && c.ok === false)
    : [];

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      {/* Header */}
      <div className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Command center
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Sourcing runs, pipelines and attention across every job.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={() => refetchOverview()}>
            <RefreshCcw className="h-4 w-4" />
            Refresh
          </Button>
          <Button onClick={() => setNewJobDialogOpen(true)}>
            <Plus className="h-4 w-4" />
            New job
          </Button>
        </div>
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Jobs"
          value={totals?.jobs ?? 0}
          icon={<Briefcase className="h-4 w-4" />}
          accent="brand"
          delta={totals?.active_runs ? { text: `${totals.active_runs} running`, positive: true } : null}
        />
        <MetricCard
          label="Candidates in pipeline"
          value={funnelTotal}
          icon={<Zap className="h-4 w-4" />}
          accent="blue"
        >
          <div className="mt-2.5 flex h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
            {PIPELINE_STAGES.map((stage) => {
              const count = totals?.stages[stage] ?? 0;
              if (count === 0) return null;
              return (
                <div
                  key={stage}
                  className={cn("h-full", PIPELINE_STAGE_META[stage].bar)}
                  style={{ width: `${(count / Math.max(funnelTotal, 1)) * 100}%` }}
                />
              );
            })}
          </div>
        </MetricCard>
        <MetricCard
          label="Verified contacts"
          value={totals?.verified_contacts ?? 0}
          icon={<MailCheck className="h-4 w-4" />}
          accent="emerald"
          delta={{ text: "email-verified", positive: true }}
        />
        <MetricCard
          label="In outreach"
          value={totals?.stages.OUTREACH ?? 0}
          icon={<Send className="h-4 w-4" />}
          accent="amber"
          delta={{ text: "to contact", positive: true }}
        >
          <div className="mt-2.5 text-[11px] text-slate-400 dark:text-slate-500">
            <span className="font-mono tabular-nums text-slate-600 dark:text-slate-300">
              {totals?.stages.SCREENING ?? 0}
            </span>{" "}
            screening ·{" "}
            <span className="font-mono tabular-nums text-slate-600 dark:text-slate-300">
              {(totals?.stages.INTERVIEW ?? 0) + (totals?.stages.OFFER ?? 0)}
            </span>{" "}
            interview/offer
          </div>
        </MetricCard>
      </div>

      {/* Attention queue */}
      <section className="mt-6">
        <h2 className="mb-3 text-sm font-semibold text-slate-900 dark:text-slate-100">
          Needs attention
        </h2>
        {overview && overview.attention.length === 0 ? (
          <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs text-slate-500 shadow-card dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            All clear — no jobs need attention right now.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {overview?.attention.map((item, i) => (
              <Link
                key={`${item.job_id}-${i}`}
                href={`/jobs/${item.job_id}`}
                className="group flex items-start gap-3 rounded-lg border border-slate-200 bg-white p-4 shadow-card transition-shadow hover:shadow-md dark:border-slate-800 dark:bg-slate-900"
              >
                <span className={cn("mt-1 h-2 w-2 shrink-0 rounded-full", toneDot[item.tone])} />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                    {item.reason}
                  </p>
                  <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400">
                    {item.job_title}
                  </p>
                  <p className="mt-1 line-clamp-2 text-[11px] text-slate-400 dark:text-slate-500">
                    {item.detail}
                  </p>
                </div>
                <ArrowUpRight className="h-4 w-4 shrink-0 text-slate-300 transition-colors group-hover:text-brand dark:text-slate-600 dark:group-hover:text-brand-light" />
              </Link>
            ))}
          </div>
        )}
      </section>

      {/* Jobs overview */}
      <section className="mt-6">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">All jobs</h2>
          <Link href="/jobs" className="text-xs font-medium text-brand hover:underline dark:text-brand-light">
            View all jobs
          </Link>
        </div>
        <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900">
          {!overview && (
            <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-400">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading…
            </div>
          )}
          {overview && overview.jobs.length === 0 && (
            <div className="flex flex-col items-center gap-2 px-4 py-12 text-center">
              <p className="text-sm font-medium text-slate-600 dark:text-slate-300">No jobs yet</p>
              <p className="max-w-sm text-xs text-slate-400">
                Create your first job and the sourcing engine will start hunting candidates.
              </p>
              <Button size="sm" className="mt-1" onClick={() => setNewJobDialogOpen(true)}>
                <Plus className="h-3.5 w-3.5" />
                Create a job
              </Button>
            </div>
          )}
          {overview && overview.jobs.length > 0 && (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800">
              {overview.jobs.map((job) => {
                const meta = JOB_STATUS_META[job.status];
                const total = Math.max(job.candidate_count, 1);
                return (
                  <li key={job.id}>
                    <Link href={`/jobs/${job.id}`} className="group flex flex-col gap-2 p-4 transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/40 sm:flex-row sm:items-center sm:justify-between">
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="truncate text-sm font-medium text-slate-900 group-hover:text-brand dark:text-slate-100 dark:group-hover:text-brand-light">
                            {job.title}
                          </span>
                          <span
                            className={cn(
                              "rounded border px-1.5 py-px text-[10px] font-medium",
                              toneChip[meta.color],
                            )}
                          >
                            {meta.label}
                          </span>
                        </div>
                        <div className="mt-2 flex h-1.5 w-full max-w-md overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                          {PIPELINE_STAGES.map((stage) => {
                            const count = job.stages[stage] ?? 0;
                            if (count === 0) return null;
                            return (
                              <div
                                key={stage}
                                className={cn("h-full", PIPELINE_STAGE_META[stage].bar)}
                                style={{ width: `${(count / total) * 100}%` }}
                              />
                            );
                          })}
                        </div>
                        <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5">
                          {PIPELINE_STAGES.filter((s) => (job.stages[s] ?? 0) > 0).map((s) => (
                            <span key={s} className="flex items-center gap-1 text-[10px] text-slate-400">
                              <span className={cn("h-1 w-1 rounded-full", PIPELINE_STAGE_META[s].dot)} />
                              {PIPELINE_STAGE_META[s].label} {job.stages[s]}
                            </span>
                          ))}
                        </div>
                      </div>
                      <span className="flex shrink-0 items-center gap-1 font-mono text-xs tabular-nums text-slate-400">
                        {job.candidate_count} candidate{job.candidate_count === 1 ? "" : "s"}
                        <ArrowUpRight className="h-3.5 w-3.5 text-slate-300 transition-colors group-hover:text-brand dark:text-slate-600 dark:group-hover:text-brand-light" />
                      </span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </section>

      {/* Provider health */}
      {providerIssues.length > 0 && (
        <section className="mt-6">
          <div className="mb-3 flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-500" />
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Provider issues
            </h2>
          </div>
          <div className="space-y-2">
            {providerIssues.map(([name, check]) => (
              <Link
                key={name}
                href="/settings"
                className="flex items-center justify-between gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs dark:border-amber-500/30 dark:bg-amber-500/10"
              >
                <div className="min-w-0">
                  <span className="font-medium capitalize text-amber-800 dark:text-amber-300">
                    {name}
                  </span>
                  <span className="ml-2 text-amber-700/80 dark:text-amber-300/70">
                    {check.message}
                  </span>
                </div>
                <ArrowUpRight className="h-3.5 w-3.5 shrink-0 text-amber-500" />
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
