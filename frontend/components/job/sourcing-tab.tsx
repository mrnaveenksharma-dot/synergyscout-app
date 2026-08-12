"use client";

import * as React from "react";
import { ArrowRight, Play, Search, SearchX, Users } from "lucide-react";
import { cn } from "@/lib/utils";
import { SourcingTerminal } from "@/components/sourcing-terminal";
import { Button } from "@/components/ui/button";
import { JobCandidateCard } from "./candidate-card";
import type { JobTabProps } from "./types";

const TERMINAL_STATUSES = ["QUEUED", "PARSING", "SOURCING", "COMPLETE"];

export function SourcingTab({ job, candidates, onPatch, onRunSourcing }: JobTabProps) {
  const [search, setSearch] = React.useState("");
  const q = search.trim().toLowerCase();
  const visible = candidates
    .filter(
      (c) =>
        !q ||
        c.full_name.toLowerCase().includes(q) ||
        c.headline.toLowerCase().includes(q) ||
        (c.current_company ?? "").toLowerCase().includes(q),
    )
    .sort((a, b) => b.fit_score - a.fit_score);

  const moveToScreening = (candidateId: string) =>
    onPatch(candidateId, { stage: "SCREENING" });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Sourcing
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Run the pipeline to discover and verify candidates for this job.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter candidates…"
              className="h-9 w-52 rounded-md border border-slate-200 bg-white pl-8 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:border-brand-light focus:outline-none focus:ring-2 focus:ring-brand-light/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            />
          </div>
          <Button size="sm" onClick={onRunSourcing}>
            <Play className="h-3.5 w-3.5" />
            Run sourcing
          </Button>
        </div>
      </div>

      {TERMINAL_STATUSES.includes(job.status) && <SourcingTerminal jobId={job.id} />}

      {visible.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-slate-300 py-16 text-center dark:border-slate-700">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 dark:bg-slate-800">
            <SearchX className="h-6 w-6 text-slate-400" />
          </div>
          <div>
            <p className="text-sm font-medium text-slate-700 dark:text-slate-200">
              No candidates found
            </p>
            <p className="mt-0.5 text-xs text-slate-400">
              Run sourcing to discover candidates, or adjust the filter above.
            </p>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {visible.map((c) => (
            <JobCandidateCard
              key={c.id}
              candidate={c}
              onOpen={() => {}}
              actionLabel="Move to screening"
              onAction={(cand) => moveToScreening(cand.id)}
            />
          ))}
        </div>
      )}

      {visible.length > 0 && (
        <p className="text-xs text-slate-400 dark:text-slate-500">
          <Users className="mr-1 inline h-3.5 w-3.5" />
          {visible.length} candidate{visible.length === 1 ? "" : "s"} · move the best-fit
          ones into Screening to keep the funnel moving.
        </p>
      )}
    </div>
  );
}
