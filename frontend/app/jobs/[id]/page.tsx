"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Loader2, Play } from "lucide-react";
import {
  fetchJob,
  fetchJobCandidates,
  fetchJobFunnel,
  runSourcing,
  patchJobCandidate,
  type JobCandidateStagePatch,
} from "@/lib/api";
import { cn } from "@/lib/utils";
import { PIPELINE_STAGE_META, type PipelineStage } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { OverviewTab } from "@/components/job/overview-tab";
import { SourcingTab } from "@/components/job/sourcing-tab";
import { ScreeningTab } from "@/components/job/screening-tab";
import { OutreachTab } from "@/components/job/outreach-tab";
import { InterviewTab } from "@/components/job/interview-tab";

type Tab = "overview" | "sourcing" | "screening" | "outreach" | "interview";

const TAB_LABEL: Record<Tab, string> = {
  overview: "Overview",
  sourcing: "Sourcing",
  screening: "Screening",
  outreach: "Outreach",
  interview: "Interview & offer",
};

const STAGE_TAB: Partial<Record<PipelineStage, Tab>> = {
  SOURCED: "sourcing",
  SCREENING: "screening",
  OUTREACH: "outreach",
  INTERVIEW: "interview",
  OFFER: "interview",
  HIRED: "interview",
};

export default function JobDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const [tab, setTab] = React.useState<Tab>("overview");

  // Deep-links from the dashboard worklist land on a specific tab (?tab=outreach).
  React.useEffect(() => {
    const t = searchParams.get("tab");
    if (t && t in TAB_LABEL) setTab(t as Tab);
  }, [searchParams]);

  const { data: job, isLoading, isError } = useQuery({
    queryKey: ["job", id],
    queryFn: () => fetchJob(id),
    enabled: !!id,
  });

  const { data: candidates = [] } = useQuery({
    queryKey: ["job-candidates", id],
    queryFn: () => fetchJobCandidates(id),
    enabled: !!id,
  });

  const { data: funnel } = useQuery({
    queryKey: ["job-funnel", id],
    queryFn: () => fetchJobFunnel(id),
    enabled: !!id,
  });

  const runMutation = useMutation({
    mutationFn: () => runSourcing(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["job", id] });
      queryClient.invalidateQueries({ queryKey: ["sourcing-status", id] });
      queryClient.invalidateQueries({ queryKey: ["job-candidates", id] });
      queryClient.invalidateQueries({ queryKey: ["job-funnel", id] });
    },
  });

  const patchMutation = useMutation({
    mutationFn: (payload: { candidateId: string; patch: JobCandidateStagePatch }) =>
      patchJobCandidate(id, payload.candidateId, payload.patch),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["job-candidates", id] });
      queryClient.invalidateQueries({ queryKey: ["job-funnel", id] });
    },
  });

  const handlePatch = (candidateId: string, patch: JobCandidateStagePatch) => {
    patchMutation.mutate({ candidateId, patch });
  };

  const selectStage = (stage: PipelineStage) => {
    const t = STAGE_TAB[stage];
    if (t) setTab(t);
  };

  const funnelData = funnel;

  if (isLoading) {
    return (
      <div className="mx-auto max-w-6xl space-y-4 px-6 py-8">
        <div className="h-4 w-24 animate-pulse rounded bg-slate-200 dark:bg-slate-800" />
        <div className="h-10 w-2/3 animate-pulse rounded bg-slate-200 dark:bg-slate-800" />
        <div className="h-40 animate-pulse rounded-lg border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
      </div>
    );
  }

  if (isError || !job) {
    return (
      <div className="flex flex-col items-center gap-3 py-16 text-center">
        <p className="text-sm font-medium text-slate-600 dark:text-slate-300">Job not found</p>
        <Button variant="outline" size="sm" asChild>
          <Link href="/jobs">
            <ArrowLeft className="h-4 w-4" />
            Back to jobs
          </Link>
        </Button>
      </div>
    );
  }

  const tabProps = {
    job,
    candidates,
    funnel: funnelData ?? {
      job_id: job.id,
      job_title: job.title,
      total: candidates.length,
      stages: {
        SOURCED: 0,
        SCREENING: 0,
        OUTREACH: 0,
        INTERVIEW: 0,
        OFFER: 0,
        HIRED: 0,
      },
      outreach: {
        NOT_CONTACTED: 0,
        CONTACTED: 0,
        RESPONDED: 0,
        INTERESTED: 0,
        REJECTED: 0,
      },
    },
    onPatch: handlePatch,
    onRunSourcing: () => runMutation.mutate(),
    onSelectStage: selectStage,
  };

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/jobs"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-brand dark:text-slate-400 dark:hover:text-brand-light"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to jobs
          </Link>
          <Button
            onClick={() => runMutation.mutate()}
            disabled={runMutation.isPending}
            size="sm"
          >
            {runMutation.isPending ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            Run sourcing
          </Button>
        </div>

        {/* Tab bar */}
        <div className="flex flex-wrap items-center gap-1 overflow-x-auto rounded-lg border border-slate-200 bg-white p-1 shadow-card dark:border-slate-800 dark:bg-slate-900">
          {(Object.keys(TAB_LABEL) as Tab[]).map((t) => {
            const active = tab === t;
            const count =
              t === "overview"
                ? funnelData?.total
                : t === "sourcing"
                  ? funnelData?.stages.SOURCED
                  : t === "screening"
                    ? (funnelData?.stages.SOURCED ?? 0) + (funnelData?.stages.SCREENING ?? 0)
                    : t === "outreach"
                      ? funnelData?.stages.OUTREACH
                      : (funnelData?.stages.INTERVIEW ?? 0) +
                        (funnelData?.stages.OFFER ?? 0) +
                        (funnelData?.stages.HIRED ?? 0);
            return (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                className={cn(
                  "inline-flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
                  active
                    ? "bg-brand text-white dark:bg-slate-100 dark:text-slate-900"
                    : "text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-200",
                )}
              >
                {TAB_LABEL[t]}
                {count !== undefined && (
                  <span
                    className={cn(
                      "rounded px-1 font-mono text-[10px] tabular-nums",
                      active
                        ? "bg-white/20 text-white dark:bg-slate-900/20 dark:text-slate-900"
                        : "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400",
                    )}
                  >
                    {count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Tab content */}
        {tab === "overview" && <OverviewTab {...tabProps} />}
        {tab === "sourcing" && <SourcingTab {...tabProps} />}
        {tab === "screening" && <ScreeningTab {...tabProps} />}
        {tab === "outreach" && <OutreachTab {...tabProps} />}
        {tab === "interview" && <InterviewTab {...tabProps} />}
      </div>
    </div>
  );
}
