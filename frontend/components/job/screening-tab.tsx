"use client";

import * as React from "react";
import { ArrowRight, ClipboardList, Search, SearchX } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { initials } from "@/lib/utils";
import { PIPELINE_STAGE_META } from "@/lib/types";
import type { JobCandidate } from "@/lib/types";
import type { JobTabProps } from "./types";

export function ScreeningTab({ candidates, onPatch }: JobTabProps) {
  const [search, setSearch] = React.useState("");
  const [notes, setNotes] = React.useState<Record<string, string>>({});
  const [noteSaved, setNoteSaved] = React.useState<Record<string, boolean>>({});
  const q = search.trim().toLowerCase();

  const pool = candidates
    .filter((c) => c.stage === "SCREENING")
    .filter(
      (c) =>
        !q ||
        c.full_name.toLowerCase().includes(q) ||
        c.headline.toLowerCase().includes(q) ||
        (c.current_company ?? "").toLowerCase().includes(q),
    )
    .sort((a, b) => b.fit_score - a.fit_score);

  const saveNote = (candidate: JobCandidate) => {
    const note = notes[candidate.id] ?? "";
    onPatch(candidate.id, { shortlist_note: note });
    setNoteSaved((prev) => ({ ...prev, [candidate.id]: true }));
    setTimeout(() => setNoteSaved((prev) => ({ ...prev, [candidate.id]: false })), 1500);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-ink">
            Screening
          </h2>
          <p className="mt-0.5 text-xs text-ink-soft">
            Review fit, add notes, and move the best candidates to Outreach.
          </p>
        </div>
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter screening…"
            className="h-9 w-52 rounded-md border border-line bg-surface pl-8 pr-3 text-xs text-ink placeholder:text-muted focus:border-accent-light focus:outline-none focus:ring-2 focus:ring-accent-light/30 dark:border-line dark:bg-surface dark:text-muted"
          />
        </div>
      </div>

      {pool.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-line py-16 text-center dark:border-line">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-canvas">
            <SearchX className="h-6 w-6 text-muted" />
          </div>
          <div>
            <p className="text-sm font-medium text-ink">
              Nothing to screen
            </p>
            <p className="mt-0.5 text-xs text-muted">
              Move candidates from Sourcing into Screening to start reviewing.
            </p>
          </div>
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-line bg-surface shadow-card dark:border-line dark:bg-surface">
          <ul className="divide-y divide-hairline">
            {pool.map((candidate) => (
              <li key={candidate.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-start sm:justify-between">
                <div className="flex min-w-0 flex-1 items-start gap-3">
                  <Avatar className="h-9 w-9 shrink-0">
                    <AvatarFallback>{initials(candidate.full_name)}</AvatarFallback>
                  </Avatar>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-medium text-ink">
                        {candidate.full_name}
                      </span>
                      <span
                        className={cn(
                          "rounded border px-1.5 py-px text-[10px] font-medium",
                          PIPELINE_STAGE_META[candidate.stage].chip,
                        )}
                      >
                        {PIPELINE_STAGE_META[candidate.stage].label}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-ink-soft">
                      {candidate.headline}
                      {candidate.current_company ? ` · ${candidate.current_company}` : ""}
                    </p>
                    <p className="mt-1.5 text-xs leading-relaxed text-ink-soft">
                      {candidate.fit_rationale || candidate.ai_summary}
                    </p>
                    <div className="mt-2.5 flex items-center gap-2">
                      <ClipboardList className="h-3.5 w-3.5 text-muted" />
                      <textarea
                        value={notes[candidate.id] ?? candidate.shortlist_note ?? ""}
                        onChange={(e) => {
                          setNotes((prev) => ({ ...prev, [candidate.id]: e.target.value }));
                          setNoteSaved((prev) => ({ ...prev, [candidate.id]: false }));
                        }}
                        placeholder="Add a screening note…"
                        rows={1}
                        className="min-w-0 flex-1 resize-none rounded-md border border-line bg-canvas px-2.5 py-1.5 text-xs text-ink-soft placeholder:text-muted focus:border-accent-light focus:bg-surface focus:outline-none dark:border-line dark:bg-surface dark:text-muted"
                      />
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => saveNote(candidate)}
                        className="shrink-0"
                      >
                        {noteSaved[candidate.id] ? "Saved" : "Save note"}
                      </Button>
                    </div>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-2 sm:flex-col">
                  <Badge
                    tone={candidate.fit_score >= 80 ? "emerald" : candidate.fit_score >= 60 ? "amber" : "slate"}
                    className="font-mono tabular-nums"
                  >
                    {candidate.fit_score}
                  </Badge>
                  <Button size="sm" onClick={() => onPatch(candidate.id, { stage: "OUTREACH" })}>
                    <ArrowRight className="h-3.5 w-3.5" />
                    Move to outreach
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
