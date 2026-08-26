"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { CalendarRange, Download, TrendingUp } from "lucide-react";
import { fetchCandidates, fetchDashboardOverview, fetchJobs } from "@/lib/api";
import { hasVerifiedContact, mockCandidateSkills } from "@/lib/mockData";
import { PIPELINE_STAGE_META, type PipelineStage } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Kicker } from "@/components/ui/editorial";

const FUNNEL_STAGES: PipelineStage[] = [
  "SOURCED",
  "SCREENING",
  "OUTREACH",
  "INTERVIEW",
  "OFFER",
  "HIRED",
];

export default function ReportsPage() {
  const { data: overview } = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: fetchDashboardOverview,
  });
  const { data: jobsData } = useQuery({
    queryKey: ["jobs"],
    queryFn: () => fetchJobs(50, 0),
  });
  const { data: candData } = useQuery({
    queryKey: ["candidates", { limit: 50 }],
    queryFn: () => fetchCandidates({ limit: 50 }),
  });

  const candidates = candData?.items ?? [];
  const jobs = jobsData?.items ?? [];
  const totals = overview?.totals;

  const verified = candidates.filter((c) => hasVerifiedContact(c)).length;
  const avg = candidates.length
    ? Math.round(
        candidates.reduce((a, c) => a + c.fit_score, 0) / candidates.length,
      )
    : 0;
  const high = candidates.filter((c) => c.fit_score >= 80).length;

  // Conversion funnel from real stage counts.
  const stages = totals?.stages;
  const funnelTop = stages
    ? Math.max(1, stages.SOURCED || 0, ...FUNNEL_STAGES.map((s) => stages[s] ?? 0))
    : 1;

  // Top skills across the pipeline, real counts.
  const skillCounts = new Map<string, number>();
  for (const c of candidates) {
    for (const s of mockCandidateSkills[c.id] ?? []) {
      skillCounts.set(s, (skillCounts.get(s) ?? 0) + 1);
    }
  }
  const topSkills = [...skillCounts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8);
  const skillMax = topSkills[0]?.[1] ?? 1;

  const kpis = [
    {
      label: "Total candidates",
      value: totals?.candidates ?? candidates.length,
      delta: totals?.sourced_today
        ? `+${totals.sourced_today} sourced today`
        : "across all jobs",
    },
    {
      label: "Strong matches",
      value: high,
      delta: candidates.length
        ? `${Math.round((high / candidates.length) * 100)}% score ≥ 80`
        : "no data yet",
    },
    {
      label: "Verified contacts",
      value: totals?.verified_contacts ?? verified,
      delta:
        verified && candidates.length
          ? `${Math.round((verified / candidates.length) * 100)}% verification rate`
          : "none yet",
    },
    {
      label: "Avg fit score",
      value: `${avg}%`,
      delta: `${jobs.length} active ${jobs.length === 1 ? "job" : "jobs"}`,
    },
  ];

  return (
    <div className="mx-auto max-w-[1400px] px-7 py-7">
      {/* header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Kicker>Sourcing analytics · all time</Kicker>
          <h1 className="mt-1 font-serif text-[30px] font-medium tracking-tight text-ink">
            Reports
          </h1>
          <p className="mt-1 text-[13px] text-ink-3">
            How your pipeline is performing across every job.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            className="flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3.5 py-2 text-[12px] font-medium text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:bg-canvas hover:text-ink"
          >
            <CalendarRange className="h-3.5 w-3.5" />
            All time
          </button>
          <button
            type="button"
            className="flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3.5 py-2 text-[12px] font-medium text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:bg-canvas hover:text-ink"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </button>
        </div>
      </div>

      {/* big numbers */}
      <div className="mt-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {kpis.map((s) => (
          <div
            key={s.label}
            className="group rounded-xl border border-line bg-surface p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-ink-4/50 hover:shadow-lift"
          >
            <Kicker className="text-[12px]">{s.label}</Kicker>
            <p className="mt-2 font-serif text-[32px] font-medium leading-none tracking-tight tabular-nums text-ink">
              {s.value}
            </p>
            <p className="mt-2.5 flex items-center gap-1 text-[11px] font-medium text-accent-2">
              <TrendingUp className="h-3 w-3" />
              {s.delta}
            </p>
          </div>
        ))}
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-[1fr_1fr]">
        {/* conversion funnel */}
        <div className="rounded-xl border border-line bg-surface p-6 shadow-card">
          <Kicker>Conversion funnel</Kicker>
          <h3 className="mt-1 font-serif text-[19px] font-medium tracking-tight text-ink">
            Stage progression
          </h3>
          <div className="mt-6 space-y-4">
            {FUNNEL_STAGES.map((stage) => {
              const count = stages?.[stage] ?? 0;
              const meta = PIPELINE_STAGE_META[stage];
              const pct = Math.round((count / funnelTop) * 100);
              return (
                <div key={stage} className="group cursor-default">
                  <div className="mb-1.5 flex items-baseline justify-between text-[11.5px]">
                    <span className="font-medium text-ink-2">{meta.label}</span>
                    <span className="tabular-nums text-ink-3">
                      <span className="font-semibold text-ink">{count}</span>
                    </span>
                  </div>
                  <div className="h-[22px] overflow-hidden rounded-md bg-canvas">
                    <div
                      className={cn(
                        "flex h-full items-center rounded-md pl-2.5 text-[9.5px] font-bold text-white transition-all duration-500 group-hover:brightness-110",
                        stage === "HIRED" ? "bg-emerald-600" : "bg-accent",
                      )}
                      style={{ width: `${Math.max(pct, count > 0 ? 6 : 0)}%` }}
                    >
                      {count > 0 && count}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* top skills */}
        <div className="rounded-xl border border-line bg-surface p-6 shadow-card">
          <Kicker>What the pipeline is made of</Kicker>
          <h3 className="mt-1 font-serif text-[19px] font-medium tracking-tight text-ink">
            Top skills
          </h3>
          <div className="mt-6 space-y-4">
            {topSkills.map(([skill, count]) => (
              <div key={skill} className="group flex items-center gap-3">
                <p className="w-28 shrink-0 truncate text-[12px] font-medium text-ink-2">
                  {skill}
                </p>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-canvas">
                  <div
                    className="h-full rounded-full bg-accent transition-all duration-500 group-hover:brightness-110"
                    style={{ width: `${(count / skillMax) * 100}%` }}
                  />
                </div>
                <p className="w-8 text-right text-[12px] font-semibold tabular-nums text-ink-2">
                  {count}
                </p>
              </div>
            ))}
            {topSkills.length === 0 && (
              <p className="py-8 text-center text-[13px] text-ink-3">
                No skill data yet — run a sourcing pass first.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
