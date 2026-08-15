"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Loader2,
  MessageSquareText,
  Plus,
  RefreshCcw,
  UserPlus,
} from "lucide-react";
import { fetchDashboardQueue } from "@/lib/api";
import { useAppStore } from "@/stores/app";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import type {
  QueueFollowup,
  QueueNewCandidate,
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
  const days = Math.round(hours / 24);
  return `${days}d ago`;
}

// When a follow-up is due, describe the wait; PAUSED means it needs a hand now.
function dueLabel(item: QueueFollowup): string {
  if (item.state === "PAUSED") return "Waiting on you";
  if (!item.next_send_at) return "Due";
  const diff = Date.now() - new Date(item.next_send_at).getTime();
  if (diff <= 0) return "Due now";
  const hours = Math.round(diff / 3600_000);
  if (hours < 24) return `Due ${hours}h ago`;
  return `Due ${Math.round(hours / 24)}d ago`;
}

function PersonLink({
  jobId,
  tab,
  children,
}: {
  jobId: string;
  tab: string;
  children: React.ReactNode;
}) {
  return (
    <Link
      href={`/jobs/${jobId}?tab=${tab}`}
      className="group flex items-center gap-3 rounded-lg border border-slate-200 bg-white p-3.5 shadow-card transition-shadow hover:shadow-md dark:border-slate-800 dark:bg-slate-900"
    >
      {children}
    </Link>
  );
}

function initials(name: string): string {
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? "")
    .join("");
}

function Avatar({ name, tone }: { name: string; tone: string }) {
  return (
    <span
      className={cn(
        "flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-xs font-semibold",
        tone,
      )}
    >
      {initials(name)}
    </span>
  );
}

export default function DashboardPage() {
  const setNewJobDialogOpen = useAppStore((s) => s.setNewJobDialogOpen);

  const { data: queue, refetch, isLoading } = useQuery({
    queryKey: ["dashboard-queue"],
    queryFn: fetchDashboardQueue,
    refetchInterval: 60_000,
  });

  const counts = queue?.counts;
  const total =
    (counts?.replies ?? 0) + (counts?.followups ?? 0) + (counts?.new_candidates ?? 0);

  return (
    <div className="mx-auto max-w-4xl px-6 py-8">
      {/* Header */}
      <div className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Today
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            {total > 0
              ? `${total} thing${total === 1 ? "" : "s"} need your attention.`
              : "Your worklist — replies to answer, follow-ups due, and new candidates."}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={() => refetch()}>
            <RefreshCcw className="h-4 w-4" />
            Refresh
          </Button>
          <Button onClick={() => setNewJobDialogOpen(true)}>
            <Plus className="h-4 w-4" />
            New job
          </Button>
        </div>
      </div>

      {isLoading && (
        <div className="flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white py-16 text-sm text-slate-400 shadow-card dark:border-slate-800 dark:bg-slate-900">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading your worklist…
        </div>
      )}

      {queue && total === 0 && (
        <div className="flex flex-col items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-16 text-center shadow-card dark:border-slate-800 dark:bg-slate-900">
          <CheckCircle2 className="h-8 w-8 text-emerald-500" />
          <p className="text-sm font-medium text-slate-700 dark:text-slate-200">
            You&apos;re all caught up
          </p>
          <p className="max-w-sm text-xs text-slate-400">
            No replies to answer, no follow-ups due, and no new candidates waiting.
            New sourcing results will show up here.
          </p>
          <Button size="sm" className="mt-1" onClick={() => setNewJobDialogOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            Start a new job
          </Button>
        </div>
      )}

      {queue && total > 0 && (
        <div className="space-y-8">
          {/* 1. Replies to answer */}
          {queue.replies.length > 0 && (
            <Section
              icon={<MessageSquareText className="h-4 w-4" />}
              title="Replies to answer"
              count={counts?.replies ?? 0}
              accent="text-emerald-600 dark:text-emerald-400"
              subtitle="Candidates who wrote back and are waiting on you."
            >
              {queue.replies.map((r: QueueReply) => (
                <PersonLink key={`${r.job_id}-${r.candidate_id}`} jobId={r.job_id} tab="outreach">
                  <Avatar name={r.candidate_name} tone="bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                      {r.candidate_name}
                    </p>
                    <p className="truncate text-xs text-slate-500 dark:text-slate-400">
                      {r.headline || r.job_title}
                    </p>
                  </div>
                  <span className="shrink-0 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400">
                    {r.outreach_status === "INTERESTED" ? "Interested" : "Replied"}
                  </span>
                  <ArrowUpRight className="h-4 w-4 shrink-0 text-slate-300 transition-colors group-hover:text-brand dark:text-slate-600 dark:group-hover:text-brand-light" />
                </PersonLink>
              ))}
            </Section>
          )}

          {/* 2. Follow-ups due */}
          {queue.followups.length > 0 && (
            <Section
              icon={<Clock className="h-4 w-4" />}
              title="Follow-ups due"
              count={counts?.followups ?? 0}
              accent="text-amber-600 dark:text-amber-400"
              subtitle="Cadence steps that need a hand — send them or let the timing lapse."
            >
              {queue.followups.map((f: QueueFollowup) => (
                <PersonLink key={f.candidate_id + f.job_id} jobId={f.job_id} tab="outreach">
                  <Avatar name={f.candidate_name} tone="bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                      {f.candidate_name}
                    </p>
                    <p className="truncate text-xs text-slate-500 dark:text-slate-400">
                      {f.reason} · {f.job_title}
                    </p>
                  </div>
                  <span className="shrink-0 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700 dark:bg-amber-500/10 dark:text-amber-400">
                    {dueLabel(f)}
                  </span>
                  <ArrowUpRight className="h-4 w-4 shrink-0 text-slate-300 transition-colors group-hover:text-brand dark:text-slate-600 dark:group-hover:text-brand-light" />
                </PersonLink>
              ))}
            </Section>
          )}

          {/* 3. New candidates */}
          {queue.new_candidates.length > 0 && (
            <Section
              icon={<UserPlus className="h-4 w-4" />}
              title="New candidates"
              count={counts?.new_candidates ?? 0}
              accent="text-blue-600 dark:text-blue-400"
              subtitle="Freshly sourced people, newest first. Screen them into the funnel."
            >
              {queue.new_candidates.map((n: QueueNewCandidate) => (
                <PersonLink key={n.candidate_id + n.job_id} jobId={n.job_id} tab="sourcing">
                  <Avatar name={n.candidate_name} tone="bg-blue-100 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                      {n.candidate_name}
                    </p>
                    <p className="truncate text-xs text-slate-500 dark:text-slate-400">
                      {n.headline || n.job_title}
                    </p>
                  </div>
                  {n.fit_score > 0 && (
                    <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      {Math.round(n.fit_score)}
                    </span>
                  )}
                  <span className="hidden shrink-0 text-[11px] text-slate-400 sm:inline">
                    {ago(n.created_at)}
                  </span>
                  <ArrowUpRight className="h-4 w-4 shrink-0 text-slate-300 transition-colors group-hover:text-brand dark:text-slate-600 dark:group-hover:text-brand-light" />
                </PersonLink>
              ))}
            </Section>
          )}
        </div>
      )}
    </div>
  );
}

function Section({
  icon,
  title,
  count,
  accent,
  subtitle,
  children,
}: {
  icon: React.ReactNode;
  title: string;
  count: number;
  accent: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <section>
      <div className="mb-3 flex items-center gap-2">
        <span className={accent}>{icon}</span>
        <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</h2>
        <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums text-slate-500 dark:bg-slate-800 dark:text-slate-300">
          {count}
        </span>
      </div>
      <p className="mb-3 text-xs text-slate-400 dark:text-slate-500">{subtitle}</p>
      <div className="space-y-2">{children}</div>
    </section>
  );
}
