"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  ArrowUp,
  ArrowUpRight,
  Briefcase,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Loader2,
  MailCheck,
  MessageSquareText,
  Plus,
  RefreshCcw,
  Send,
  Users,
} from "lucide-react";
import { fetchDashboardOverview, fetchDashboardQueue } from "@/lib/api";
import { useAppStore } from "@/stores/app";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { PageShell } from "@/components/page-shell";
import { PIPELINE_STAGE_META } from "@/lib/types";
import type {
  DashboardAttentionItem,
  DashboardRun,
  PipelineStage,
  QueueFollowup,
  QueueReply,
} from "@/lib/types";

// Turn an ISO timestamp into a short "3h ago" / "2d ago" relative label.
function ago(iso: string | null): string {
  if (!iso) return "";
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.round(diff / 60_000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

function dueLabel(item: QueueFollowup): string {
  if (item.state === "PAUSED") return "Waiting on you";
  if (!item.next_send_at) return "Due";
  const diff = Date.now() - new Date(item.next_send_at).getTime();
  if (diff <= 0) return "Due now";
  const hours = Math.round(diff / 3600_000);
  if (hours < 24) return `Due ${hours}h ago`;
  return `Due ${Math.round(hours / 24)}d ago`;
}

// Each run-level attention row already knows its job; map its tone to the tab
// where the action happens so one click lands the user in the right place.
const TONE_TO_TAB: Record<DashboardAttentionItem["tone"], string> = {
  red: "sourcing",
  blue: "sourcing",
  amber: "screening",
  green: "outreach",
};

const TONE_STYLES: Record<
  DashboardAttentionItem["tone"],
  { icon: React.ReactNode }
> = {
  red: {
    icon: <AlertTriangle className="h-4 w-4 text-red-500" />,
  },
  blue: {
    icon: <Loader2 className="h-4 w-4 animate-spin text-live" />,
  },
  amber: {
    icon: <ClipboardCheck className="h-4 w-4 text-amber-500" />,
  },
  green: {
    icon: <Send className="h-4 w-4 text-live" />,
  },
};

// A large single-metric stat card — Ashby style: white card, big number,
// colored icon chip, optional delta pill.
function StatCard({
  label,
  value,
  icon,
  href,
  tint,
  delta,
  deltaLabel,
}: {
  label: string;
  value: React.ReactNode;
  icon: React.ReactNode;
  href: string;
  tint: string;
  delta?: number;
  deltaLabel?: string;
}) {
  return (
    <Link
      href={href}
      className="group flex flex-col gap-3 rounded-xl border border-line bg-surface px-5 py-4 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-ink-4/50 hover:shadow-lift"
    >
      <div className="flex items-center justify-between">
        <span className={cn("flex h-8 w-8 items-center justify-center rounded-lg", tint)}>
          {icon}
        </span>
        <ArrowUpRight className="h-4 w-4 text-ink-4/50 transition-colors group-hover:text-accent" />
      </div>
      <div>
        <div className="flex items-baseline gap-2">
          <span className="font-serif text-[28px] font-medium leading-none tracking-tight tabular-nums text-ink">
            {value}
          </span>
          {delta !== undefined && delta > 0 && (
            <span className="inline-flex items-center gap-0.5 rounded-full bg-accent-3 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-accent">
              <ArrowUp className="h-3 w-3" />
              {delta} {deltaLabel}
            </span>
          )}
        </div>
        <div className="mt-2 text-[12px] font-medium text-ink-3">{label}</div>
      </div>
    </Link>
  );
}

// One "act now" row — a run-level prompt (attention) or a person waiting. Every
// row is a link straight to the tab where the user resolves it.
function ActionRow({
  href,
  icon,
  title,
  detail,
  badge,
  badgeTone,
}: {
  href: string;
  icon: React.ReactNode;
  title: string;
  detail: string;
  badge?: string;
  badgeTone?: string;
}) {
  return (
    <Link
      href={href}
      className="group flex items-center gap-3 rounded-lg border border-line bg-surface px-3.5 py-2.5 shadow-card transition-shadow hover:shadow-card-hover"
    >
      <span className="shrink-0">{icon}</span>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-ink">
          {title}
        </p>
        <p className="truncate text-xs text-ink-soft">
          {detail}
        </p>
      </div>
      {badge && (
        <span
          className={cn(
            "shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium",
            badgeTone ?? "bg-canvas text-ink-soft",
          )}
        >
          {badge}
        </span>
      )}
      <ArrowUpRight className="h-4 w-4 shrink-0 text-transparent transition-colors group-hover:text-accent" />
    </Link>
  );
}

// Status pill for a sourcing run — blue = live, red = failed, amber = thin,
// slate = clean finish.
const RUN_STATUS_PILL: Record<DashboardRun["status"], { label: string; cls: string }> = {
  RUNNING: {
    label: "Running",
    cls: "border border-live/30 bg-live/10 text-live",
  },
  COMPLETE: {
    label: "Complete",
    cls: "border border-line bg-canvas text-ink-soft",
  },
  COMPLETE_UNDER_TARGET: {
    label: "Under target",
    cls: "border border-amber-300 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-400",
  },
  FAILED: {
    label: "Failed",
    cls: "border border-red-300 bg-red-50 text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-400",
  },
};

// One honest run-level row — real SourcingRun aggregates, no fabricated traces.
function RunFeedRow({ run }: { run: DashboardRun }) {
  const pill = RUN_STATUS_PILL[run.status];
  const finished = run.finished_at ?? run.started_at;
  return (
    <Link
      href={`/jobs/${run.job_id}?tab=sourcing`}
      className="group block rounded-lg border border-line bg-surface px-3.5 py-2.5 shadow-card transition-shadow hover:shadow-card-hover"
    >
      <div className="flex items-center gap-2">
        {run.status === "RUNNING" ? (
          <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-live" />
        ) : (
          <Activity className="h-3.5 w-3.5 shrink-0 text-muted" />
        )}
        <span className="min-w-0 flex-1 truncate text-sm font-medium text-ink">
          {run.job_title}
        </span>
        <span
          className={cn(
            "shrink-0 rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide",
            pill.cls,
          )}
        >
          {pill.label}
        </span>
        <span className="hidden shrink-0 font-mono text-[10px] text-muted sm:inline">
          {ago(finished)}
        </span>
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-0.5 pl-5.5 font-mono text-[11px] tabular-nums text-ink-soft">
        <span>{run.queries_issued} queries</span>
        <span className="text-hairline">·</span>
        <span>{run.urls_seen} URLs</span>
        <span className="text-hairline">·</span>
        <span className="font-medium text-ink">
          {run.new_candidates} found
        </span>
        <span className="text-hairline">·</span>
        <span>{run.internal_pool_hits} pool hits</span>
        {run.api_cost_estimate > 0 && (
          <>
            <span className="text-hairline">·</span>
            <span>~{run.api_cost_estimate.toFixed(1)} cost</span>
          </>
        )}
      </div>
    </Link>
  );
}

export default function DashboardPage() {
  const setNewJobDialogOpen = useAppStore((s) => s.setNewJobDialogOpen);

  const {
    data: queue,
    refetch: refetchQueue,
    isLoading: queueLoading,
  } = useQuery({
    queryKey: ["dashboard-queue"],
    queryFn: fetchDashboardQueue,
    refetchInterval: 60_000,
  });
  const {
    data: overview,
    refetch: refetchOverview,
    isLoading: overviewLoading,
  } = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: fetchDashboardOverview,
    refetchInterval: 60_000,
  });

  const isLoading = queueLoading || overviewLoading;
  const refetch = () => {
    refetchQueue();
    refetchOverview();
  };

  const replies = queue?.replies ?? [];
  const followups = queue?.followups ?? [];
  const attention = overview?.attention ?? [];
  const totals = overview?.totals;
  const runs = overview?.runs ?? [];

  // "Act now" = a person or a run is actually waiting on a decision.
  const actionCount = replies.length + followups.length + attention.length;

  // Cross-job funnel — the stages that describe pipeline health, in order.
  const funnelStages: PipelineStage[] = [
    "SOURCED",
    "SCREENING",
    "OUTREACH",
    "INTERVIEW",
  ];
  const funnelMax = totals
    ? Math.max(1, ...funnelStages.map((s) => totals.stages[s] ?? 0))
    : 1;

  return (
    <PageShell
      breadcrumbs={[{ label: "Home", href: "/" }, { label: "Dashboard" }]}
      title="Today"
      subtitle={
        actionCount > 0
          ? `${actionCount} thing${actionCount === 1 ? "" : "s"} need${actionCount === 1 ? "s" : ""} your attention — each links straight to where to act.`
          : "Your command center — what needs you now, and everything in flight."
      }
      actions={
        <>
          <Button variant="outline" onClick={refetch}>
            <RefreshCcw className="h-4 w-4" />
            Refresh
          </Button>
          <Button onClick={() => setNewJobDialogOpen(true)}>
            <Plus className="h-4 w-4" />
            New job
          </Button>
        </>
      }
    >
      {isLoading && (
        <div className="flex items-center justify-center gap-2 rounded-xl border border-line bg-surface py-16 text-sm text-muted shadow-card">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading your command center…
        </div>
      )}

      {!isLoading && (
        <div className="space-y-6">
          {/* Stat cards — each jumps to where the number lives */}
          {totals && (
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <StatCard
                label="Active jobs"
                value={totals.jobs}
                href="/jobs"
                tint="bg-accent-soft text-accent"
                icon={<Briefcase className="h-[18px] w-[18px]" />}
              />
              <StatCard
                label="Candidates"
                value={totals.candidates}
                href="/talent-pool"
                tint="bg-accent-soft text-accent"
                icon={<Users className="h-[18px] w-[18px]" />}
                delta={totals.sourced_today}
                deltaLabel="today"
              />
              <StatCard
                label="Outreach-ready"
                value={totals.verified_contacts}
                href="/talent-pool?filter=verified"
                tint="bg-emerald-50 text-emerald-600 dark:bg-emerald-500/10 dark:text-emerald-400"
                icon={<MailCheck className="h-[18px] w-[18px]" />}
                delta={totals.verified_today}
                deltaLabel="today"
              />
              <StatCard
                label="Live runs"
                value={totals.active_runs}
                href="/runs"
                tint="bg-amber-50 text-amber-600 dark:bg-amber-500/10 dark:text-amber-400"
                icon={<Activity className="h-[18px] w-[18px]" />}
              />
            </div>
          )}

          {/* COMMAND CENTER — two columns: live runs (left), worklist + funnel (right) */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* LEFT — Active Sourcing Runs (honest, real run-level data) */}
            <section className="rounded-xl border border-line bg-surface shadow-card">
              <div className="flex items-center gap-2 border-b border-line px-4 py-3">
                <Activity className="h-4 w-4 text-accent" />
                <h2 className="text-sm font-semibold text-ink">Active sourcing runs</h2>
                {runs.length > 0 && (
                  <span className="ml-auto rounded-full bg-canvas px-2 py-0.5 text-xs font-medium tabular-nums text-ink-soft">
                    {runs.length}
                  </span>
                )}
              </div>
              <div className="p-4">
                {runs.length === 0 ? (
                  <div className="rounded-lg border border-dashed border-line px-4 py-10 text-center text-sm text-muted">
                    No runs in flight. Start a job to see live sourcing here.
                  </div>
                ) : (
                  <div className="space-y-2">
                    {runs.map((run) => (
                      <RunFeedRow key={run.id} run={run} />
                    ))}
                  </div>
                )}
              </div>
            </section>

            {/* RIGHT — Task Inbox + Pipeline Health Funnel */}
            <div className="space-y-6">
              <section className="rounded-xl border border-line bg-surface shadow-card">
                <div className="flex items-center gap-2 border-b border-line px-4 py-3">
                  <ClipboardCheck className="h-4 w-4 text-accent" />
                  <h2 className="text-sm font-semibold text-ink">Task inbox</h2>
                  {actionCount > 0 && (
                    <span className="ml-auto rounded-full bg-accent-soft px-2 py-0.5 text-xs font-semibold tabular-nums text-accent">
                      {actionCount}
                    </span>
                  )}
                </div>
                <div className="p-4">
                  {actionCount === 0 ? (
                    <div className="flex flex-col items-center gap-2 px-4 py-10 text-center">
                      <div className="flex h-11 w-11 items-center justify-center rounded-full bg-live/10">
                        <CheckCircle2 className="h-6 w-6 text-live" />
                      </div>
                      <p className="text-sm font-medium text-ink">
                        You&apos;re all caught up
                      </p>
                      <p className="max-w-xs text-xs text-muted">
                        No replies to answer, no follow-ups due, and nothing
                        waiting on a decision.
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {/* Live replies — a person is waiting */}
                      {replies.map((r: QueueReply) => (
                        <ActionRow
                          key={`reply-${r.job_id}-${r.candidate_id}`}
                          href={`/jobs/${r.job_id}?tab=outreach`}
                          icon={
                            <MessageSquareText className="h-4 w-4 text-live" />
                          }
                          title={`${r.candidate_name} replied`}
                          detail={`${r.headline || r.job_title} · answer them in Outreach`}
                          badge={
                            r.outreach_status === "INTERESTED"
                              ? "Interested"
                              : "Replied"
                          }
                          badgeTone="border border-live/30 bg-live/10 text-live"
                        />
                      ))}

                      {/* Run-level prompts — failed / in progress / ready to move on */}
                      {attention.map((a: DashboardAttentionItem, i: number) => (
                        <ActionRow
                          key={`att-${a.job_id}-${i}`}
                          href={`/jobs/${a.job_id}?tab=${TONE_TO_TAB[a.tone]}`}
                          icon={TONE_STYLES[a.tone].icon}
                          title={`${a.job_title} — ${a.reason}`}
                          detail={a.detail}
                        />
                      ))}

                      {/* Follow-ups due — send them or let the timing lapse */}
                      {followups.map((f: QueueFollowup) => (
                        <ActionRow
                          key={`fu-${f.candidate_id}-${f.job_id}`}
                          href={`/jobs/${f.job_id}?tab=outreach`}
                          icon={<Clock className="h-4 w-4 text-amber-500" />}
                          title={f.candidate_name}
                          detail={`${f.reason} · ${f.job_title}`}
                          badge={dueLabel(f)}
                          badgeTone="border border-amber-300 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-400"
                        />
                      ))}
                    </div>
                  )}
                </div>
              </section>

              {/* Pipeline Health Funnel — cross-job stage counts */}
              {totals && (
                <section className="rounded-xl border border-line bg-surface shadow-card">
                  <div className="flex items-center gap-2 border-b border-line px-4 py-3">
                    <Users className="h-4 w-4 text-accent" />
                    <h2 className="text-sm font-semibold text-ink">Pipeline health</h2>
                  </div>
                  <div className="space-y-3 p-4">
                    {funnelStages.map((stage) => {
                      const count = totals.stages[stage] ?? 0;
                      const meta = PIPELINE_STAGE_META[stage];
                      const pct = Math.round((count / funnelMax) * 100);
                      return (
                        <div key={stage}>
                          <div className="mb-1.5 flex items-center justify-between text-xs">
                            <span className="font-medium text-ink-soft">
                              {meta.label}
                            </span>
                            <span className="tabular-nums text-muted">
                              {count}
                            </span>
                          </div>
                          <div className="h-2 w-full overflow-hidden rounded-full bg-canvas">
                            <div
                              className="h-full rounded-full bg-accent"
                              style={{ width: `${Math.max(pct, count > 0 ? 4 : 0)}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </section>
              )}
            </div>
          </div>
        </div>
      )}
    </PageShell>
  );
}
