"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart3, Briefcase, Gauge, MailCheck, Users } from "lucide-react";
import { fetchCandidates, fetchDashboardStats, fetchJobs } from "@/lib/api";
import { hasVerifiedContact, mockCandidateSkills } from "@/lib/mockData";
import { MetricCard } from "@/components/dashboard/metric-card";
import { Sparkline } from "@/components/dashboard/sparkline";

const SCORE_TREND = [62, 66, 64, 71, 69, 74, 76];
const RUNS_TREND = [8, 10, 9, 12, 14, 15, 17];

export default function ReportsPage() {
  const { data: stats } = useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: fetchDashboardStats,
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
  const verified = candidates.filter((c) => hasVerifiedContact(c)).length;
  const avg = candidates.length
    ? Math.round(candidates.reduce((a, c) => a + c.fit_score, 0) / candidates.length)
    : 0;
  const high = candidates.filter((c) => c.fit_score >= 80).length;

  const skillCounts = new Map<string, number>();
  for (const c of candidates) {
    for (const s of mockCandidateSkills[c.id] ?? []) {
      skillCounts.set(s, (skillCounts.get(s) ?? 0) + 1);
    }
  }
  const topSkills = [...skillCounts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10);

  return (
    <div className="mx-auto max-w-5xl px-6 py-8">
      <div className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
          Reports
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Sourcing intelligence across every run, job and candidate.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Total runs"
          value={jobs.length}
          icon={<BarChart3 className="h-4 w-4" />}
          accent="brand"
          delta={{ text: "+4 wk", positive: true }}
        >
          <div className="mt-3 flex items-center justify-between">
            <span className="text-[11px] text-slate-400">this month</span>
            <Sparkline data={RUNS_TREND} stroke="#3A506B" />
          </div>
        </MetricCard>
        <MetricCard
          label="Candidates"
          value={candidates.length}
          icon={<Users className="h-4 w-4" />}
          accent="blue"
          delta={{ text: "+6 day", positive: true }}
        >
          <div className="mt-3 text-[11px] text-slate-400">
            <span className="font-mono text-slate-600 dark:text-slate-300">{high}</span>{" "}
            strong matches (≥80)
          </div>
        </MetricCard>
        <MetricCard
          label="Verified contacts"
          value={verified}
          icon={<MailCheck className="h-4 w-4" />}
          accent="emerald"
          delta={null}
        >
          <div className="mt-3 text-[11px] text-slate-400">
            {verified && candidates.length
              ? `${Math.round((verified / candidates.length) * 100)}% verification rate`
              : "no candidates yet"}
          </div>
        </MetricCard>
        <MetricCard
          label="Avg fit score"
          value={avg}
          icon={<Gauge className="h-4 w-4" />}
          accent="amber"
          delta={{ text: "+3 pts", positive: true }}
        >
          <div className="mt-3 flex items-center justify-between">
            <span className="text-[11px] text-slate-400">trending up</span>
            <Sparkline data={SCORE_TREND} stroke="#D97706" />
          </div>
        </MetricCard>
      </div>

      <div className="mt-6 overflow-hidden rounded-lg border border-slate-200 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900">
        <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
            <Briefcase className="h-4 w-4 text-brand dark:text-brand-light" />
            Top skills across the pipeline
          </h2>
        </div>
        <div className="divide-y divide-slate-100 dark:divide-slate-800">
          {topSkills.map(([skill, count]) => {
            const max = topSkills[0]?.[1] ?? 1;
            return (
              <div
                key={skill}
                className="flex items-center gap-3 px-5 py-2.5"
              >
                <span className="w-44 shrink-0 truncate font-mono text-xs text-slate-600 dark:text-slate-300">
                  {skill}
                </span>
                <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-brand-light to-emerald-500"
                    style={{ width: `${(count / max) * 100}%` }}
                  />
                </div>
                <span className="w-8 shrink-0 text-right font-mono text-xs tabular-nums text-slate-500 dark:text-slate-400">
                  {count}
                </span>
              </div>
            );
          })}
          {topSkills.length === 0 && (
            <p className="px-5 py-10 text-center text-sm text-slate-400">
              No skill data yet — run a sourcing pass first.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
