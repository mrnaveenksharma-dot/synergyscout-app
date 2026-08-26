"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Briefcase,
  Loader2,
  MapPin,
  Plus,
} from "lucide-react";
import { fetchJobs } from "@/lib/api";
import { useAppStore } from "@/stores/app";
import { formatDate, cn } from "@/lib/utils";
import { JOB_STATUS_META, flattenSkills, type Job } from "@/lib/types";
import { Kicker } from "@/components/ui/editorial";

// Warm status pill tones matching the editorial palette.
const STATUS_TONE: Record<string, string> = {
  slate: "border-line bg-canvas text-ink-2",
  emerald: "border-accent-4 bg-accent-3 text-accent",
  amber: "border-amber-200 bg-amber-50 text-amber-700",
  blue: "border-sky-200 bg-sky-50 text-sky-700",
  red: "border-rose-200 bg-rose-50 text-rose-600",
};

export default function JobsPage() {
  const router = useRouter();
  const setNewJobDialogOpen = useAppStore((s) => s.setNewJobDialogOpen);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["jobs"],
    queryFn: () => fetchJobs(50, 0),
  });

  const jobs = data?.items ?? [];

  return (
    <div className="mx-auto max-w-[1400px] px-7 py-7">
      {/* header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Kicker>Open requisitions</Kicker>
          <h1 className="mt-1 font-serif text-[30px] font-medium tracking-tight text-ink">
            Jobs
          </h1>
          <p className="mt-1 text-[13px] text-ink-3">
            {data
              ? `${data.total} sourcing ${data.total === 1 ? "job" : "jobs"}`
              : "Sourcing jobs"}
          </p>
        </div>
        <button
          type="button"
          onClick={() => setNewJobDialogOpen(true)}
          className="flex items-center gap-2 rounded-[10px] bg-accent px-4 py-2 text-[12.5px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]"
        >
          <Plus className="h-4 w-4" />
          New job
        </button>
      </div>

      {/* content */}
      <div className="rise-in mt-6 overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        {isLoading ? (
          <div className="flex items-center justify-center gap-2 py-20 text-[13px] text-ink-3">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading jobs…
          </div>
        ) : isError ? (
          <div className="py-20 text-center text-[13px] text-rose-500">
            Failed to load jobs.
          </div>
        ) : jobs.length === 0 ? (
          <div className="flex flex-col items-center gap-3 px-4 py-20 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-canvas">
              <Briefcase className="h-6 w-6 text-ink-4" />
            </div>
            <p className="text-[14px] font-medium text-ink-2">No jobs yet</p>
            <p className="max-w-sm text-[12.5px] text-ink-3">
              Create your first sourcing job and Synergy Scout will hunt, parse
              and verify candidates automatically.
            </p>
            <button
              type="button"
              onClick={() => setNewJobDialogOpen(true)}
              className="mt-1 flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-accent/40 hover:text-accent"
            >
              <Plus className="h-3.5 w-3.5" />
              Create a job
            </button>
          </div>
        ) : (
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-line-2 bg-paper/60 text-[10.5px] font-semibold uppercase tracking-[0.1em] text-ink-4">
                <th className="px-5 py-3.5">Job</th>
                <th className="hidden px-4 py-3.5 md:table-cell">Location</th>
                <th className="px-4 py-3.5">Status</th>
                <th className="px-4 py-3.5 text-right">Candidates</th>
                <th className="hidden px-4 py-3.5 text-right sm:table-cell">
                  Created
                </th>
                <th className="w-12 px-4 py-3.5" />
              </tr>
            </thead>
            <tbody>
              {jobs.map((job: Job) => {
                const meta = JOB_STATUS_META[job.status];
                const skills = flattenSkills(job.parsed_skills);
                return (
                  <tr
                    key={job.id}
                    onClick={() => router.push(`/jobs/${job.id}`)}
                    className="group cursor-pointer border-b border-line-2/70 transition-colors duration-100 last:border-0 hover:bg-paper"
                  >
                    <td className="px-5 py-3.5">
                      <p className="text-[13.5px] font-semibold text-ink transition-colors group-hover:text-accent-2">
                        {job.title}
                      </p>
                      {skills.length > 0 && (
                        <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                          {skills.slice(0, 4).map((skill) => (
                            <span
                              key={skill}
                              className="rounded-md bg-canvas px-2 py-0.5 text-[10.5px] font-medium text-ink-2"
                            >
                              {skill}
                            </span>
                          ))}
                          {skills.length > 4 && (
                            <span className="text-[10.5px] text-ink-4">
                              +{skills.length - 4}
                            </span>
                          )}
                        </div>
                      )}
                    </td>
                    <td className="hidden px-4 py-3.5 text-[12px] text-ink-2 md:table-cell">
                      {job.location_constraints ? (
                        <span className="flex items-center gap-1">
                          <MapPin className="h-3 w-3 text-ink-4" />
                          {job.location_constraints}
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={cn(
                          "inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium",
                          STATUS_TONE[meta.color] ?? STATUS_TONE.slate,
                        )}
                      >
                        {meta.label}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 text-right text-[13px] font-semibold tabular-nums text-ink">
                      {job.candidate_count ?? "—"}
                    </td>
                    <td className="hidden px-4 py-3.5 text-right text-[12px] text-ink-3 sm:table-cell">
                      {formatDate(job.created_at)}
                    </td>
                    <td className="px-4 py-3.5">
                      <ArrowUpRight className="h-4 w-4 text-ink-4 transition-colors group-hover:text-accent" />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
