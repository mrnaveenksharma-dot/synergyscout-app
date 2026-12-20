"use client";

import * as React from "react";
import {
  Calendar,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  MapPin,
  Play,
  Sparkles,
} from "lucide-react";
import { formatDate } from "@/lib/utils";
import { getLinkedInProfile, type JobCandidate } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { JobCandidateCard } from "./candidate-card";
import { StageGate, nextActionHint } from "./stage-gate";
import type { JobTabProps } from "./types";

const toneMap: Record<string, "slate" | "emerald" | "amber" | "blue" | "red"> = {
  slate: "slate",
  emerald: "emerald",
  amber: "amber",
  blue: "blue",
  red: "red",
};

export function OverviewTab({ job, candidates, funnel, onRunSourcing, onSelectStage }: JobTabProps) {
  const [jdOpen, setJdOpen] = React.useState(false);
  const [selectedCandidate, setSelectedCandidate] = React.useState<JobCandidate | null>(null);
  const linkedInProfile = getLinkedInProfile(selectedCandidate?.raw_data ?? null);
  const statusMeta = toneMap[job.status === "COMPLETE" ? "emerald" : job.status === "FAILED" ? "red" : "blue"];

  const sourced = funnel.stages.SOURCED;
  const screening = funnel.stages.SCREENING;
  const outreach = funnel.stages.OUTREACH;
  const interviewing = funnel.stages.INTERVIEW + funnel.stages.OFFER + funnel.stages.HIRED;
  const contacted = funnel.outreach.CONTACTED + funnel.outreach.RESPONDED + funnel.outreach.INTERESTED;

  return (
    <div className="space-y-5">
      {/* Job card */}
      <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-white">
                {job.title}
              </h1>
              <Badge tone={statusMeta}>{job.status}</Badge>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-slate-500 dark:text-slate-400">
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
            {job.parsed_skills.length > 0 && (
              <div className="mt-3 flex flex-wrap items-center gap-1.5">
                {job.parsed_skills.slice(0, 10).map((skill) => (
                  <span
                    key={skill}
                    className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  >
                    {skill}
                  </span>
                ))}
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

      {job.status === "DRAFT" && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 dark:border-amber-500/30 dark:bg-amber-500/10">
          <p className="text-sm font-semibold text-amber-900 dark:text-amber-300">
            This job is saved as a draft
          </p>
          <p className="mt-1 text-xs leading-relaxed text-amber-800 dark:text-amber-200/80">
            Synergy Scout could not fully interpret the job description when it was created.
            You can still start sourcing; the sourcing pipeline will try parsing it again.
          </p>
          <Button size="sm" className="mt-3" onClick={onRunSourcing}>
            <Play className="h-3.5 w-3.5" />
            Retry parsing &amp; start sourcing
          </Button>
        </div>
      )}

      {/* Stage gate */}
      <StageGate funnel={funnel} onSelectStage={onSelectStage} />

      {/* Pipeline summary */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <SummaryTile label="Sourced" value={sourced} sub="discovered & ready" accent="bg-blue-500" />
        <SummaryTile label="Screening" value={screening} sub="under review" accent="bg-violet-500" />
        <SummaryTile label="Outreach" value={outreach} sub={`${contacted} contacted`} accent="bg-amber-500" />
        <SummaryTile label="Interview+" value={interviewing} sub="interview → hired" accent="bg-emerald-500" />
      </div>

      {/* Candidate results are visible immediately on the job overview. */}
      {candidates.length > 0 && (
        <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                Sourced candidates
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Top matches for this job, ranked by fit score.
              </p>
            </div>
            <Button size="sm" variant="outline" onClick={() => onSelectStage("SOURCED")}>
              View all {candidates.length} candidates
            </Button>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {[...candidates]
              .sort((a, b) => b.fit_score - a.fit_score)
              .slice(0, 6)
              .map((candidate) => (
                <JobCandidateCard key={candidate.id} candidate={candidate} onOpen={setSelectedCandidate} />
              ))}
          </div>
        </section>
      )}

      {/* Next step */}
      <div className="flex items-start gap-3 rounded-lg border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900">
        <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-brand-light to-midnight-600 text-white">
          <Sparkles className="h-4 w-4" />
        </span>
        <div className="min-w-0">
          <p className="text-sm font-medium text-slate-800 dark:text-slate-100">
            What&apos;s next
          </p>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            {nextActionHint(funnel)}
          </p>
        </div>
      </div>

      <Dialog open={!!selectedCandidate} onOpenChange={(open) => { if (!open) setSelectedCandidate(null); }}>
        <DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto">
          {selectedCandidate && (
            <>
              <DialogHeader>
                <DialogTitle>{selectedCandidate.full_name}</DialogTitle>
                <DialogDescription>{selectedCandidate.headline || "Candidate profile"}{selectedCandidate.current_company ? " · " + selectedCandidate.current_company : ""}{selectedCandidate.location ? " · " + selectedCandidate.location : ""}</DialogDescription>
              </DialogHeader>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={selectedCandidate.fit_score >= 80 ? "emerald" : selectedCandidate.fit_score >= 60 ? "amber" : "slate"}>{selectedCandidate.fit_score}% fit</Badge>
                {selectedCandidate.linkedin_url && <a href={selectedCandidate.linkedin_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:underline">LinkedIn <ExternalLink className="h-3 w-3" /></a>}
                {selectedCandidate.github_url && <a href={selectedCandidate.github_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:underline">GitHub <ExternalLink className="h-3 w-3" /></a>}
                {selectedCandidate.portfolio_url && <a href={selectedCandidate.portfolio_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:underline">Portfolio <ExternalLink className="h-3 w-3" /></a>}
              </div>
              {selectedCandidate.ai_summary && <section className="space-y-1"><h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Profile summary</h3><p className="text-sm leading-relaxed text-slate-700 dark:text-slate-300">{selectedCandidate.ai_summary}</p></section>}
              {selectedCandidate.fit_rationale && <section className="space-y-1 rounded-lg bg-emerald-50 p-3 dark:bg-emerald-500/10"><h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-800 dark:text-emerald-300">Why this candidate matches</h3><p className="text-sm leading-relaxed text-emerald-900 dark:text-emerald-200">{selectedCandidate.fit_rationale}</p></section>}
              {linkedInProfile?.about && <section className="space-y-1"><h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">About</h3><p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700 dark:text-slate-300">{linkedInProfile.about}</p></section>}
              {linkedInProfile?.skills?.length ? <section className="space-y-2"><h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Skills</h3><div className="flex flex-wrap gap-1.5">{linkedInProfile.skills.map((skill) => <span key={skill} className="rounded border border-slate-200 bg-slate-50 px-2 py-1 text-xs text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">{skill}</span>)}</div></section> : null}
              {linkedInProfile?.experience?.length ? <section className="space-y-2"><h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Experience</h3><div className="space-y-3">{linkedInProfile.experience.map((item, index) => <div key={item.role + item.company + index} className="border-l-2 border-slate-200 pl-3 dark:border-slate-700"><p className="text-sm font-medium text-slate-900 dark:text-slate-100">{item.role}</p><p className="text-xs text-slate-500">{item.company}{item.period ? " · " + item.period : ""}</p>{item.description && <p className="mt-1 whitespace-pre-wrap text-xs leading-relaxed text-slate-600 dark:text-slate-400">{item.description}</p>}</div>)}</div></section> : null}
              {linkedInProfile?.education?.length ? <section className="space-y-2"><h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Education</h3>{linkedInProfile.education.map((item, index) => <div key={item.school + index}><p className="text-sm font-medium text-slate-900 dark:text-slate-100">{item.school}</p><p className="text-xs text-slate-500">{item.degree}{item.period ? " · " + item.period : ""}</p></div>)}</section> : null}
              {!linkedInProfile && !selectedCandidate.ai_summary && !selectedCandidate.fit_rationale && <p className="text-sm text-slate-500">Additional profile information has not been captured for this candidate yet.</p>}
            </>
          )}
        </DialogContent>
      </Dialog>

      {/* Job description */}
      <div>
        <button
          type="button"
          onClick={() => setJdOpen((v) => !v)}
          className="flex w-full items-center gap-2 rounded-lg border border-slate-200 bg-white px-5 py-4 text-left shadow-card transition-colors hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:hover:bg-slate-800/40"
        >
          {jdOpen ? (
            <ChevronDown className="h-4 w-4 text-slate-400" />
          ) : (
            <ChevronRight className="h-4 w-4 text-slate-400" />
          )}
          <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Job description
          </span>
        </button>
        {jdOpen && (
          <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 px-5 py-4 font-mono text-xs leading-relaxed text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
            {job.raw_text || "No job description provided."}
          </pre>
        )}
      </div>
    </div>
  );
}

function SummaryTile({ label, value, sub, accent }: { label: string; value: number; sub: string; accent: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center gap-2">
        <span className={`h-1.5 w-1.5 rounded-full ${accent}`} />
        <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</span>
      </div>
      <div className="mt-1.5 font-mono text-2xl font-semibold tabular-nums text-slate-900 dark:text-white">
        {value}
      </div>
      <div className="mt-0.5 text-[11px] text-slate-400 dark:text-slate-500">{sub}</div>
    </div>
  );
}
