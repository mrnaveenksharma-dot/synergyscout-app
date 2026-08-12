"use client";

import * as React from "react";
import { ArrowRight, CalendarCheck2, CheckCircle2, Search, SearchX, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { initials } from "@/lib/utils";
import { PIPELINE_STAGE_META, type PipelineStage } from "@/lib/types";
import type { JobTabProps } from "./types";

const AFTER_OUTREACH: PipelineStage[] = ["INTERVIEW", "OFFER", "HIRED"];

export function InterviewTab({ candidates, onPatch }: JobTabProps) {
  const [search, setSearch] = React.useState("");
  const q = search.trim().toLowerCase();

  const pool = candidates
    .filter((c) => AFTER_OUTREACH.includes(c.stage))
    .filter(
      (c) =>
        !q ||
        c.full_name.toLowerCase().includes(q) ||
        c.headline.toLowerCase().includes(q) ||
        (c.current_company ?? "").toLowerCase().includes(q),
    )
    .sort(
      (a, b) =>
        AFTER_OUTREACH.indexOf(a.stage) - AFTER_OUTREACH.indexOf(b.stage) ||
        b.fit_score - a.fit_score,
    );

  const advance = (candidateId: string, next: PipelineStage) =>
    onPatch(candidateId, { stage: next });

  const nextStage = (stage: PipelineStage): PipelineStage | null => {
    const idx = AFTER_OUTREACH.indexOf(stage);
    if (idx < 0 || idx >= AFTER_OUTREACH.length - 1) return null;
    return AFTER_OUTREACH[idx + 1];
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Interview &amp; offer
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Track candidates through interviews, offers and hires.
          </p>
        </div>
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter interview…"
            className="h-9 w-52 rounded-md border border-slate-200 bg-white pl-8 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:border-brand-light focus:outline-none focus:ring-2 focus:ring-brand-light/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          />
        </div>
      </div>

      {pool.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-slate-300 py-16 text-center dark:border-slate-700">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 dark:bg-slate-800">
            <SearchX className="h-6 w-6 text-slate-400" />
          </div>
          <div>
            <p className="text-sm font-medium text-slate-700 dark:text-slate-200">
              No interviews yet
            </p>
            <p className="mt-0.5 text-xs text-slate-400">
              Candidates reach this stage after a successful outreach.
            </p>
          </div>
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900">
          <ul className="divide-y divide-slate-100 dark:divide-slate-800">
            {pool.map((candidate) => {
              const meta = PIPELINE_STAGE_META[candidate.stage];
              const next = nextStage(candidate.stage);
              return (
                <li key={candidate.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex min-w-0 items-center gap-3">
                    <Avatar className="h-9 w-9 shrink-0">
                      <AvatarFallback>{initials(candidate.full_name)}</AvatarFallback>
                    </Avatar>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                          {candidate.full_name}
                        </span>
                        <span className={cn("rounded border px-1.5 py-px text-[10px] font-medium", meta.chip)}>
                          {meta.label}
                        </span>
                      </div>
                      <p className="truncate text-xs text-slate-500 dark:text-slate-400">
                        {candidate.headline}
                        {candidate.current_company ? ` · ${candidate.current_company}` : ""}
                      </p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <Badge
                      tone={candidate.fit_score >= 80 ? "emerald" : candidate.fit_score >= 60 ? "amber" : "slate"}
                      className="font-mono tabular-nums"
                    >
                      {candidate.fit_score}
                    </Badge>
                    {next && (
                      <Button size="sm" onClick={() => advance(candidate.id, next)}>
                        {next === "HIRED" ? (
                          <CheckCircle2 className="h-3.5 w-3.5" />
                        ) : next === "OFFER" ? (
                          <Sparkles className="h-3.5 w-3.5" />
                        ) : (
                          <ArrowRight className="h-3.5 w-3.5" />
                        )}
                        {next === "OFFER" ? "Send offer" : next === "HIRED" ? "Mark hired" : "Advance"}
                      </Button>
                    )}
                    {candidate.stage === "HIRED" && (
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                        <CalendarCheck2 className="h-3.5 w-3.5" />
                        Hired
                      </span>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
