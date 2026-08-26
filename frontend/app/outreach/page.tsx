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
  RefreshCcw,
  Send,
} from "lucide-react";
import { fetchDashboardQueue } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { SyncRepliesButton } from "@/components/outreach/sync-replies";
import type { QueueFollowup, QueueReply } from "@/lib/types";

function initials(name: string): string {
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? "")
    .join("");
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

function Row({
  jobId,
  name,
  headline,
  tone,
  badge,
  badgeTone,
}: {
  jobId: string;
  name: string;
  headline: string;
  tone: string;
  badge: string;
  badgeTone: string;
}) {
  return (
    <Link
      href={`/jobs/${jobId}?tab=outreach`}
      className="group flex items-center gap-3 rounded-lg border border-line bg-surface p-3.5 shadow-card transition-shadow hover:shadow-md dark:border-line dark:bg-surface"
    >
      <span
        className={cn(
          "flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-xs font-semibold",
          tone,
        )}
      >
        {initials(name)}
      </span>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-ink">{name}</p>
        <p className="truncate text-xs text-ink-soft">{headline}</p>
      </div>
      <span className={cn("shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium", badgeTone)}>
        {badge}
      </span>
      <ArrowUpRight className="h-4 w-4 shrink-0 text-muted transition-colors group-hover:text-accent dark:text-ink-soft dark:group-hover:text-accent" />
    </Link>
  );
}

export default function OutreachPage() {
  const { data: queue, refetch, isLoading } = useQuery({
    queryKey: ["dashboard-queue"],
    queryFn: fetchDashboardQueue,
    refetchInterval: 60_000,
  });

  const replies = queue?.replies ?? [];
  const followups = queue?.followups ?? [];
  const total = replies.length + followups.length;

  return (
    <div className="mx-auto w-full max-w-[1600px] px-6 py-5">
      <div className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">
            Outreach
          </h1>
          <p className="mt-1 text-sm text-ink-soft">
            Live conversations across every job — replies to answer and follow-ups due.
          </p>
        </div>
        <Button variant="outline" onClick={() => refetch()}>
          <RefreshCcw className="h-4 w-4" />
          Refresh
        </Button>
      </div>

      <div className="mb-6 flex flex-wrap items-start justify-between gap-3 rounded-xl border border-line bg-surface px-4 py-3 shadow-card">
        <div className="flex items-start gap-2.5">
          <MessageSquareText className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
          <div>
            <p className="text-[13px] font-semibold text-ink">Sync replies from LinkedIn</p>
            <p className="mt-0.5 max-w-md text-[12px] text-ink-soft">
              Open your LinkedIn messages tab, then sync. The extension reads only
              what&apos;s on screen — you review and pick which replies to import.
              Nothing runs in the background.
            </p>
          </div>
        </div>
        <SyncRepliesButton
          replies={replies}
          followups={followups}
          onApplied={() => refetch()}
        />
      </div>

      {isLoading && (
        <div className="flex items-center justify-center gap-2 rounded-lg border border-line bg-surface py-16 text-sm text-muted shadow-card dark:border-line dark:bg-surface">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading…
        </div>
      )}

      {queue && total === 0 && (
        <div className="flex flex-col items-center gap-2 rounded-lg border border-line bg-surface px-4 py-16 text-center shadow-card dark:border-line dark:bg-surface">
          <CheckCircle2 className="h-8 w-8 text-emerald-500" />
          <p className="text-sm font-medium text-ink">
            Nothing in flight
          </p>
          <p className="max-w-sm text-xs text-muted">
            No replies waiting and no follow-ups due. Send outreach from a job&apos;s
            Outreach tab and it&apos;ll show up here.
          </p>
          <Button size="sm" className="mt-1" asChild>
            <Link href="/jobs">
              <Send className="h-3.5 w-3.5" />
              Go to jobs
            </Link>
          </Button>
        </div>
      )}

      {queue && total > 0 && (
        <div className="space-y-6">
          {replies.length > 0 && (
            <section>
              <div className="mb-3 flex items-center gap-2">
                <MessageSquareText className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                <h2 className="text-sm font-semibold text-ink">
                  Replies to answer
                </h2>
                <span className="rounded-full bg-canvas px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums text-ink-soft dark:bg-canvas dark:text-muted">
                  {replies.length}
                </span>
              </div>
              <div className="space-y-2">
                {replies.map((r: QueueReply) => (
                  <Row
                    key={r.candidate_id + r.job_id}
                    jobId={r.job_id}
                    name={r.candidate_name}
                    headline={r.headline || r.job_title}
                    tone="bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                    badge={r.outreach_status === "INTERESTED" ? "Interested" : "Replied"}
                    badgeTone="bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400"
                  />
                ))}
              </div>
            </section>
          )}

          {followups.length > 0 && (
            <section>
              <div className="mb-3 flex items-center gap-2">
                <Clock className="h-4 w-4 text-amber-600 dark:text-amber-400" />
                <h2 className="text-sm font-semibold text-ink">
                  Follow-ups due
                </h2>
                <span className="rounded-full bg-canvas px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums text-ink-soft dark:bg-canvas dark:text-muted">
                  {followups.length}
                </span>
              </div>
              <div className="space-y-2">
                {followups.map((f: QueueFollowup) => (
                  <Row
                    key={f.candidate_id + f.job_id}
                    jobId={f.job_id}
                    name={f.candidate_name}
                    headline={`${f.reason} · ${f.job_title}`}
                    tone="bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300"
                    badge={dueLabel(f)}
                    badgeTone="bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-400"
                  />
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
