"use client";

import * as React from "react";
import {
  Calendar,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  MapPin,
  Play,
  Sparkles,
  X,
} from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { updateJobSkills } from "@/lib/api";
import { flattenSkills, toSkillMap } from "@/lib/types";
import { formatDate } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { StageGate, nextActionHint } from "./stage-gate";
import type { JobTabProps } from "./types";

const toneMap: Record<string, "slate" | "emerald" | "amber" | "blue" | "red"> = {
  slate: "slate",
  emerald: "emerald",
  amber: "amber",
  blue: "blue",
  red: "red",
};

export function OverviewTab({ job, funnel, onRunSourcing, onSelectStage }: JobTabProps) {
  const [jdOpen, setJdOpen] = React.useState(true);
  const queryClient = useQueryClient();
  const statusMeta = toneMap[job.status === "COMPLETE" ? "emerald" : job.status === "FAILED" ? "red" : "blue"];

  const sourced = funnel.stages.SOURCED;
  const screening = funnel.stages.SCREENING;
  const outreach = funnel.stages.OUTREACH;
  const interviewing = funnel.stages.INTERVIEW + funnel.stages.OFFER + funnel.stages.HIRED;
  const contacted = funnel.outreach.CONTACTED + funnel.outreach.RESPONDED + funnel.outreach.INTERESTED;

  const statedSkills = flattenSkills(job.parsed_skills);
  const inferredSkills = flattenSkills(job.inferred_skills);
  const booleanQueries = job.generated_xray_queries ?? [];
  const booleanText = booleanQueries.join("\n\n");

  // Removing an inferred chip drops that skill from every category and asks the
  // backend to rebuild the Boolean search so the box below the JD stays in sync.
  const skillsMutation = useMutation({
    mutationFn: (next: Record<string, string[]>) => updateJobSkills(job.id, next),
    onSuccess: (updated) => {
      queryClient.setQueryData(["job", job.id], updated);
      queryClient.invalidateQueries({ queryKey: ["job", job.id] });
    },
  });

  const removeInferred = (skill: string) => {
    const map = toSkillMap(job.inferred_skills);
    const next: Record<string, string[]> = {};
    for (const [category, list] of Object.entries(map)) {
      const kept = list.filter((s) => s.toLowerCase() !== skill.toLowerCase());
      if (kept.length) next[category] = kept;
    }
    skillsMutation.mutate(next);
  };

  return (
    <div className="space-y-5">
      {/* Job card */}
      <div className="rounded-lg border border-line bg-surface p-5 shadow-card dark:border-line dark:bg-surface">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-semibold tracking-tight text-ink">
                {job.title}
              </h1>
              <Badge tone={statusMeta}>{job.status}</Badge>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-soft">
              {job.location_constraints && (
                <span className="inline-flex items-center gap-1.5">
                  <MapPin className="h-3.5 w-3.5" />
                  {job.location_constraints}
                </span>
              )}
              <span className="inline-flex items-center gap-1.5 font-mono text-xs tabular-nums">
                <Calendar className="h-3.5 w-3.5" />
                {formatDate(job.created_at)}
              </span>
            </div>

            {/* Skills the recruiter wrote in the JD */}
            {statedSkills.length > 0 && (
              <div className="mt-3">
                <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wide text-muted">
                  From your description
                </p>
                <div className="flex flex-wrap items-center gap-1.5">
                  {statedSkills.slice(0, 20).map((skill) => (
                    <span
                      key={skill}
                      className="rounded border border-line bg-canvas px-2 py-0.5 font-mono text-[11px] text-ink-soft dark:border-line dark:bg-canvas dark:text-muted"
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Skills Synergy Scout added to complete a thin JD (removable) */}
            {inferredSkills.length > 0 && (
              <div className="mt-3">
                <p className="mb-1.5 inline-flex items-center gap-1 text-[11px] font-medium uppercase tracking-wide text-accent">
                  <Sparkles className="h-3 w-3" />
                  Added by Synergy Scout
                </p>
                <div className="flex flex-wrap items-center gap-1.5">
                  {inferredSkills.map((skill) => (
                    <span
                      key={skill}
                      className="inline-flex items-center gap-1 rounded border border-accent/30 bg-accent/5 px-2 py-0.5 font-mono text-[11px] text-accent dark:border-accent-light/30 dark:bg-accent-soft dark:text-accent"
                    >
                      {skill}
                      <button
                        type="button"
                        onClick={() => removeInferred(skill)}
                        disabled={skillsMutation.isPending}
                        aria-label={`Remove ${skill}`}
                        className="rounded-full p-0.5 transition-colors hover:bg-accent/15 disabled:opacity-40 dark:hover:bg-accent/20"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
                </div>
                <p className="mt-1.5 text-[11px] text-muted">
                  Guessed from the role to widen the search. Remove any that don&apos;t fit.
                </p>
              </div>
            )}
          </div>
          <Button onClick={onRunSourcing}>
            <Play className="h-4 w-4" />
            Run sourcing
          </Button>
        </div>

        {funnel.total === 0 && (
          <p className="mt-4 rounded-md border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-700 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-300">
            No candidates yet. Click <span className="font-medium">Run sourcing</span> to
            discover candidates for this job.
          </p>
        )}
      </div>

      {/* Stage gate */}
      <StageGate funnel={funnel} onSelectStage={onSelectStage} />

      {/* Pipeline summary */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <SummaryTile label="Sourced" value={sourced} sub="discovered & ready" accent="bg-blue-500" />
        <SummaryTile label="Screening" value={screening} sub="under review" accent="bg-accent" />
        <SummaryTile label="Outreach" value={outreach} sub={`${contacted} contacted`} accent="bg-amber-500" />
        <SummaryTile label="Interview+" value={interviewing} sub="interview → hired" accent="bg-emerald-500" />
      </div>

      {/* Next step */}
      <div className="flex items-start gap-3 rounded-lg border border-line bg-surface p-4 shadow-card dark:border-line dark:bg-surface">
        <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-accent to-accent text-white">
          <Sparkles className="h-4 w-4" />
        </span>
        <div className="min-w-0">
          <p className="text-sm font-medium text-ink">
            What&apos;s next
          </p>
          <p className="mt-0.5 text-xs text-ink-soft">
            {nextActionHint(funnel)}
          </p>
        </div>
      </div>

      {/* Job description */}
      <div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setJdOpen((v) => !v)}
            className="flex flex-1 items-center gap-2 rounded-lg border border-line bg-surface px-5 py-4 text-left shadow-card transition-colors hover:bg-canvas dark:border-line dark:bg-surface dark:hover:bg-canvas/40"
          >
            {jdOpen ? (
              <ChevronDown className="h-4 w-4 text-muted" />
            ) : (
              <ChevronRight className="h-4 w-4 text-muted" />
            )}
            <span className="text-sm font-semibold text-ink">
              Job description
            </span>
          </button>
          <CopyButton text={job.raw_text || ""} label="Copy job description" />
        </div>
        {jdOpen && (
          <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded-lg border border-line bg-canvas px-5 py-4 font-mono text-xs leading-relaxed text-ink-soft dark:border-line dark:bg-surface dark:text-muted">
            {job.raw_text || "No job description provided."}
          </pre>
        )}
      </div>

      {/* Boolean search — kept right below the JD, in sync with the skills above */}
      {booleanQueries.length > 0 && (
        <div>
          <div className="flex items-center gap-2 rounded-lg border border-line bg-surface px-5 py-4 shadow-card dark:border-line dark:bg-surface">
            <span className="text-sm font-semibold text-ink">
              Boolean search
            </span>
            <span className="rounded bg-canvas px-1.5 py-0.5 font-mono text-[10px] tabular-nums text-ink-soft dark:bg-canvas dark:text-muted">
              {booleanQueries.length}
            </span>
            <div className="ml-auto">
              <CopyButton text={booleanText} label="Copy Boolean search" />
            </div>
          </div>
          <div className="mt-2 space-y-2">
            {booleanQueries.map((q, i) => (
              <div
                key={i}
                className="flex items-start gap-2 rounded-lg border border-line bg-canvas px-4 py-3 dark:border-line dark:bg-surface"
              >
                <pre className="flex-1 overflow-x-auto whitespace-pre-wrap break-words font-mono text-xs leading-relaxed text-ink-soft">
                  {q}
                </pre>
                <CopyButton text={q} label={`Copy query ${i + 1}`} />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

/** A small copy-to-clipboard button that flips to a checkmark for ~1.5s. */
function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = React.useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard blocked (insecure context / permissions) — no-op; the text
      // is still visible on screen for a manual copy.
    }
  };

  return (
    <button
      type="button"
      onClick={copy}
      aria-label={label}
      title={label}
      className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-line bg-surface text-ink-soft transition-colors hover:bg-canvas hover:text-ink dark:border-line dark:bg-surface dark:text-muted dark:hover:bg-canvas dark:hover:text-muted"
    >
      {copied ? (
        <Check className="h-4 w-4 text-emerald-500" />
      ) : (
        <Copy className="h-4 w-4" />
      )}
    </button>
  );
}

function SummaryTile({ label, value, sub, accent }: { label: string; value: number; sub: string; accent: string }) {
  return (
    <div className="rounded-lg border border-line bg-surface p-4 shadow-card dark:border-line dark:bg-surface">
      <div className="flex items-center gap-2">
        <span className={`h-1.5 w-1.5 rounded-full ${accent}`} />
        <span className="text-xs font-medium text-ink-soft">{label}</span>
      </div>
      <div className="mt-1.5 font-mono text-2xl font-semibold tabular-nums text-ink">
        {value}
      </div>
      <div className="mt-0.5 text-[11px] text-muted">{sub}</div>
    </div>
  );
}
