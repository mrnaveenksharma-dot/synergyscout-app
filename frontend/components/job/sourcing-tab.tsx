"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Play, Search, SearchX, Users } from "lucide-react";
import { cn } from "@/lib/utils";
import { SourcingTerminal } from "@/components/sourcing-terminal";
import { Button } from "@/components/ui/button";
import { JobCandidateCard } from "./candidate-card";
import type { JobTabProps } from "./types";

const TERMINAL_STATUSES = ["QUEUED", "PARSING", "SOURCING", "COMPLETE", "FAILED"];

export function SourcingTab({ job, candidates, onPatch, onRunSourcing }: JobTabProps) {
  const [search, setSearch] = React.useState("");
  const router = useRouter();
  const openCandidate = (id: string) => router.push(`/candidates/${id}`);
  const q = search.trim().toLowerCase();
  // Sourcing is the freshly-discovered pool. Once a candidate is moved forward
  // it belongs to Screening/Outreach/etc — so it should leave this tab rather
  // than appear in two places at once.
  const visible = candidates
    .filter((c) => c.stage === "SOURCED")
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
          <h2 className="text-sm font-semibold text-ink">
            Sourcing
          </h2>
          <p className="mt-0.5 text-xs text-ink-soft">
            Run the pipeline to discover and verify candidates for this job.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter candidates…"
              className="h-9 w-52 rounded-md border border-line bg-surface pl-8 pr-3 text-xs text-ink placeholder:text-muted focus:border-accent-light focus:outline-none focus:ring-2 focus:ring-accent-light/30 dark:border-line dark:bg-surface dark:text-muted"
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
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-line py-16 text-center dark:border-line">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-canvas">
            <SearchX className="h-6 w-6 text-muted" />
          </div>
          <div>
            <p className="text-sm font-medium text-ink">
              No candidates found
            </p>
            <p className="mt-0.5 text-xs text-muted">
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
              onOpen={(cand) => openCandidate(cand.id)}
              actionLabel="Move to screening"
              onAction={(cand) => moveToScreening(cand.id)}
            />
          ))}
        </div>
      )}

      {visible.length > 0 && (
        <p className="text-xs text-muted">
          <Users className="mr-1 inline h-3.5 w-3.5" />
          {visible.length} candidate{visible.length === 1 ? "" : "s"} · move the best-fit
          ones into Screening to keep the funnel moving.
        </p>
      )}
    </div>
  );
}
