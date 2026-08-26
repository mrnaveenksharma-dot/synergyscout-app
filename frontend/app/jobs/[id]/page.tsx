"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Calendar,
  Linkedin,
  Loader2,
  Mail,
  MapPin,
  Play,
  RefreshCw,
  ShieldCheck,
  Users,
} from "lucide-react";
import {
  fetchJob,
  fetchJobCandidates,
  runSourcing,
  patchJobCandidate,
  type JobCandidateStagePatch,
} from "@/lib/api";
import { cn, initials, formatDate } from "@/lib/utils";
import {
  PIPELINE_STAGES,
  flattenSkills,
  type PipelineStage,
  type JobCandidate,
} from "@/lib/types";
import { Avatar, avatarColor } from "@/components/ui/editorial";
import { SourcingTerminal } from "@/components/sourcing-terminal";

const TERMINAL_STATUSES = ["QUEUED", "PARSING", "SOURCING", "COMPLETE", "FAILED"];

// Warm editorial dots per stage — kept distinct but on the paper palette rather
// than the loud semantic blue/violet/etc used elsewhere.
const STAGE_META: Record<
  PipelineStage,
  { label: string; dot: string; hint: string }
> = {
  SOURCED: { label: "Sourced", dot: "bg-[#3e5370]", hint: "Fresh from search" },
  SCREENING: { label: "Screening", dot: "bg-[#6e4a7b]", hint: "Under review" },
  OUTREACH: { label: "Outreach", dot: "bg-[#8a6a2c]", hint: "Reaching out" },
  INTERVIEW: { label: "Interview", dot: "bg-[#2a5a4b]", hint: "In conversation" },
  OFFER: { label: "Offer", dot: "bg-[#24635b]", hint: "Offer on the table" },
  HIRED: { label: "Hired", dot: "bg-[#9a4b2a]", hint: "Signed & closed" },
};

function fitTone(score: number) {
  if (score >= 80) return "bg-accent-3 text-accent";
  if (score >= 60) return "bg-amber-50 text-amber-700";
  return "bg-canvas text-ink-3";
}

/* ---------------------------- kanban card -------------------------- */

function KanbanCard({
  candidate,
  onOpen,
  index,
}: {
  candidate: JobCandidate;
  onOpen: (id: string) => void;
  index: number;
}) {
  const meta = STAGE_META[candidate.stage];
  const rawSkills = candidate.raw_data?.["skills"];
  const skills = Array.isArray(rawSkills)
    ? (rawSkills as unknown[]).filter((s): s is string => typeof s === "string")
    : [];
  return (
    <button
      onClick={() => onOpen(candidate.id)}
      style={{ animationDelay: `${index * 40}ms` }}
      className="rise-in group relative w-full rounded-xl border border-line bg-surface p-4 text-left shadow-card transition-all duration-200 hover:-translate-y-[3px] hover:border-accent/40 hover:shadow-lift active:translate-y-0"
    >
      {/* hover accent bar */}
      <span className="absolute inset-x-0 top-0 h-[3px] rounded-t-xl bg-transparent transition-colors duration-200 group-hover:bg-accent" />

      <div className="flex items-start gap-3">
        <Avatar
          initials={initials(candidate.full_name)}
          color={avatarColor(candidate.full_name)}
          size="md"
        />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <p className="truncate text-[13.5px] font-semibold text-ink transition-colors group-hover:text-accent-2">
              {candidate.full_name}
            </p>
            {candidate.fit_score >= 90 && (
              <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-amber-50 text-[9px] text-amber-500">
                ★
              </span>
            )}
          </div>
          <p className="mt-0.5 truncate text-[12px] text-ink-2">{candidate.headline}</p>
          {(candidate.current_company || candidate.location) && (
            <p className="mt-0.5 flex items-center gap-1 truncate text-[11px] text-ink-3">
              {candidate.current_company && (
                <>
                  <span className="truncate">{candidate.current_company}</span>
                </>
              )}
              {candidate.current_company && candidate.location && <span>·</span>}
              {candidate.location && (
                <>
                  <MapPin className="h-3 w-3 shrink-0" />
                  <span className="truncate">{candidate.location}</span>
                </>
              )}
            </p>
          )}
        </div>
        <span
          className={cn(
            "shrink-0 rounded-full px-2 py-0.5 text-[10.5px] font-semibold tabular-nums",
            fitTone(candidate.fit_score),
          )}
        >
          {candidate.fit_score}
        </span>
      </div>

      {/* skills + contact signals */}
      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        {skills.slice(0, 3).map((sk) => (
          <span
            key={sk}
            className="rounded-md bg-canvas px-2 py-0.5 text-[10.5px] font-medium text-ink-2 transition-colors duration-150 group-hover:bg-accent-3/70 group-hover:text-accent-2"
          >
            {sk}
          </span>
        ))}
        {candidate.linkedin_url && (
          <span
            className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10.5px] font-medium text-[#0a66c2]"
            title="LinkedIn profile"
          >
            <Linkedin className="h-3 w-3" />
          </span>
        )}
        {candidate.has_verified_email ? (
          <span
            className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10.5px] font-medium text-accent"
            title="Verified email"
          >
            <ShieldCheck className="h-3 w-3" />
          </span>
        ) : candidate.has_email ? (
          <span
            className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10.5px] font-medium text-ink-4"
            title="Email found (unverified)"
          >
            <Mail className="h-3 w-3" />
          </span>
        ) : null}
      </div>

      {/* footer */}
      <div className="mt-3.5 flex items-center justify-between border-t border-line-2 pt-3">
        <span className="flex items-center gap-1.5 text-[11px] text-ink-3">
          <span className={cn("h-1.5 w-1.5 rounded-full", meta.dot)} />
          {candidate.source_channel === "INTERNAL_POOL" ? (
            <span className="inline-flex items-center gap-1">
              <RefreshCw className="h-3 w-3" /> From pool
            </span>
          ) : (
            meta.label
          )}
        </span>
        <span className="font-mono text-[10.5px] tabular-nums text-ink-4">
          {formatDate(candidate.created_at)}
        </span>
      </div>
    </button>
  );
}

/* ------------------------------ column ----------------------------- */

function Column({
  stage,
  candidates,
  onOpen,
}: {
  stage: PipelineStage;
  candidates: JobCandidate[];
  onOpen: (id: string) => void;
}) {
  const meta = STAGE_META[stage];
  return (
    <div className="flex w-[292px] shrink-0 flex-col">
      {/* header */}
      <div className="mb-3 flex items-center gap-2 px-1">
        <span className={cn("h-2 w-2 rounded-full", meta.dot)} />
        <h3 className="text-[13px] font-semibold text-ink">{meta.label}</h3>
        <span className="rounded-full bg-surface px-2 py-0.5 text-[10.5px] font-semibold text-ink-3 ring-1 ring-line">
          {candidates.length}
        </span>
        <span className="ml-auto hidden text-[10.5px] text-ink-4 xl:block">{meta.hint}</span>
      </div>

      {/* cards */}
      <div className="min-h-[120px] flex-1 space-y-3 overflow-y-auto rounded-xl bg-canvas/70 p-2.5 pt-2 ring-1 ring-line-2/70">
        {candidates.length === 0 ? (
          <p className="px-2 py-6 text-center text-[11.5px] text-ink-4">
            No one here yet
          </p>
        ) : (
          candidates.map((c, i) => (
            <KanbanCard key={c.id} candidate={c} onOpen={onOpen} index={i} />
          ))
        )}
      </div>
    </div>
  );
}

/* ------------------------------- page ------------------------------ */

export default function JobDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const router = useRouter();
  const queryClient = useQueryClient();

  const { data: job, isLoading, isError } = useQuery({
    queryKey: ["job", id],
    queryFn: () => fetchJob(id),
    enabled: !!id,
    // While a run is live, poll so the terminal + counts advance without a manual
    // refresh; stop polling once the job settles.
    refetchInterval: (query) => {
      const s = query.state.data?.status;
      return s === "QUEUED" || s === "PARSING" || s === "SOURCING" ? 2000 : false;
    },
  });

  const { data: candidates = [] } = useQuery({
    queryKey: ["job-candidates", id],
    queryFn: () => fetchJobCandidates(id),
    enabled: !!id,
    refetchInterval: () => {
      const s = job?.status;
      return s === "QUEUED" || s === "PARSING" || s === "SOURCING" ? 3000 : false;
    },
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

  const openCandidate = (candidateId: string) =>
    router.push(`/candidates/${candidateId}`);

  const byStage = React.useMemo(() => {
    const map = {} as Record<PipelineStage, JobCandidate[]>;
    for (const stage of PIPELINE_STAGES) map[stage] = [];
    for (const c of candidates) {
      (map[c.stage] ?? map.SOURCED).push(c);
    }
    // Best-fit first within each column.
    for (const stage of PIPELINE_STAGES) {
      map[stage].sort((a, b) => b.fit_score - a.fit_score);
    }
    return map;
  }, [candidates]);

  if (isLoading) {
    return (
      <div className="mx-auto w-full max-w-[1600px] space-y-4 px-6 py-6">
        <div className="h-4 w-24 animate-pulse rounded bg-canvas" />
        <div className="h-10 w-2/3 animate-pulse rounded bg-canvas" />
        <div className="flex gap-4">
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-64 w-[292px] shrink-0 animate-pulse rounded-xl bg-canvas"
            />
          ))}
        </div>
      </div>
    );
  }

  if (isError || !job) {
    return (
      <div className="flex flex-col items-center gap-3 py-16 text-center">
        <p className="text-sm font-medium text-ink-3">Job not found</p>
        <Link
          href="/jobs"
          className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-sm font-medium text-ink-2 shadow-card transition-colors hover:border-accent/40 hover:text-accent"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to jobs
        </Link>
      </div>
    );
  }

  const running =
    job.status === "QUEUED" || job.status === "PARSING" || job.status === "SOURCING";
  const skills = flattenSkills(job.parsed_skills);
  const verified = candidates.filter((c) => c.has_verified_email).length;

  return (
    <div className="mx-auto w-full max-w-[1600px] px-6 py-6">
      {/* top bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/jobs"
          className="inline-flex items-center gap-1.5 text-[12.5px] font-medium text-ink-3 transition-colors hover:text-accent"
        >
          <ArrowLeft className="h-4 w-4" />
          Jobs
        </Link>
        <button
          type="button"
          onClick={() => runMutation.mutate()}
          disabled={runMutation.isPending || running}
          className="inline-flex items-center gap-2 rounded-[10px] bg-accent px-4 py-2 text-[12.5px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98] disabled:opacity-60"
        >
          {runMutation.isPending || running ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Play className="h-3.5 w-3.5" />
          )}
          Run sourcing
        </button>
      </div>

      {/* identity header */}
      <div className="mt-5">
        <p className="font-serif text-[13px] italic text-ink-3">Open requisition</p>
        <h1 className="mt-1 font-serif text-[30px] font-medium leading-tight tracking-tight text-ink">
          {job.title}
        </h1>
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12.5px] text-ink-3">
          {job.location_constraints && (
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5" />
              {job.location_constraints}
            </span>
          )}
          <span className="inline-flex items-center gap-1.5">
            <Calendar className="h-3.5 w-3.5" />
            {formatDate(job.created_at)}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Users className="h-3.5 w-3.5" />
            {candidates.length} in pipeline
          </span>
          {verified > 0 && (
            <span className="inline-flex items-center gap-1.5 text-accent">
              <ShieldCheck className="h-3.5 w-3.5" />
              {verified} verified
            </span>
          )}
        </div>
        {skills.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            {skills.slice(0, 8).map((sk) => (
              <span
                key={sk}
                className="rounded-md bg-canvas px-2 py-0.5 text-[10.5px] font-medium text-ink-2"
              >
                {sk}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* live run terminal */}
      {TERMINAL_STATUSES.includes(job.status) && (
        <div className="mt-5">
          <SourcingTerminal jobId={job.id} />
        </div>
      )}

      {/* empty state */}
      {candidates.length === 0 && !running ? (
        <div className="mt-6 flex flex-col items-center gap-3 rounded-xl border border-dashed border-line py-16 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-canvas text-ink-3">
            <Users className="h-6 w-6" />
          </div>
          <div>
            <p className="text-sm font-medium text-ink">No candidates yet</p>
            <p className="mt-0.5 text-xs text-ink-3">
              Click <span className="font-medium">Run sourcing</span> to discover
              candidates for this role.
            </p>
          </div>
        </div>
      ) : (
        /* kanban board */
        <div className="mt-6 flex gap-4 overflow-x-auto pb-4">
          {PIPELINE_STAGES.map((stage) => (
            <Column
              key={stage}
              stage={stage}
              candidates={byStage[stage]}
              onOpen={openCandidate}
            />
          ))}
        </div>
      )}
    </div>
  );
}
