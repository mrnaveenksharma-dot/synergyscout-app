"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, Briefcase, Loader2, Plus, Trash2 } from "lucide-react";
import { deleteJob, fetchJobs } from "@/lib/api";
import { useAppStore } from "@/stores/app";
import { formatDate } from "@/lib/utils";
import { JOB_STATUS_META, type Job } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

const toneMap: Record<string, "slate" | "emerald" | "amber" | "blue" | "red"> = {
  slate: "slate",
  emerald: "emerald",
  amber: "amber",
  blue: "blue",
  red: "red",
};

export default function JobsPage() {
  const router = useRouter();
  const setNewJobDialogOpen = useAppStore((s) => s.setNewJobDialogOpen);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["jobs"],
    queryFn: () => fetchJobs(50, 0),
  });

  const jobs = data?.items ?? [];
  const queryClient = useQueryClient();
  const deleteMutation = useMutation({
    mutationFn: deleteJob,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const handleDelete = (job: Job) => {
    const confirmed = window.confirm(
      `Delete "${job.title}"? This removes the job and its pipeline history, but keeps candidate profiles in the shared Talent Pool.`,
    );
    if (confirmed) deleteMutation.mutate(job.id);
  };

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <div className="mb-6 flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Jobs
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            {data ? (
              <>
                {data.total} {data.total === 1 ? "sourcing job" : "sourcing jobs"}
              </>
            ) : (
              "Sourcing jobs"
            )}
          </p>
        </div>
        <Button onClick={() => setNewJobDialogOpen(true)}>
          <Plus className="h-4 w-4" />
          New job
        </Button>
      </div>

      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900">
        {isLoading && (
          <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-400">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading jobs…
          </div>
        )}

        {isError && (
          <div className="py-16 text-center text-sm text-red-500">
            Failed to load jobs.
          </div>
        )}

        {!isLoading && !isError && jobs.length === 0 && (
          <div className="flex flex-col items-center gap-3 px-4 py-16 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 dark:bg-slate-800">
              <Briefcase className="h-6 w-6 text-slate-400" />
            </div>
            <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
              No jobs yet
            </p>
            <p className="max-w-sm text-xs text-slate-400">
              Create your first sourcing job and Synergy Scout will hunt, parse
              and verify candidates automatically.
            </p>
            <Button
              variant="outline"
              size="sm"
              className="mt-1"
              onClick={() => setNewJobDialogOpen(true)}
            >
              <Plus className="h-4 w-4" />
              Create a job
            </Button>
          </div>
        )}

        {!isLoading && !isError && jobs.length > 0 && (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-5">Job</TableHead>
                <TableHead className="hidden md:table-cell">Location</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Candidates</TableHead>
                <TableHead className="hidden pr-5 text-right sm:table-cell">
                  Created
                </TableHead>
                <TableHead className="w-10 px-2" />
              </TableRow>
            </TableHeader>
            <TableBody>
              {jobs.map((job: Job) => {
                const meta = JOB_STATUS_META[job.status];
                return (
                  <TableRow
                    key={job.id}
                    className="group cursor-pointer"
                    onClick={() => router.push(`/jobs/${job.id}`)}
                  >
                    <TableCell className="pl-5">
                      <Link
                        href={`/jobs/${job.id}`}
                        onClick={(e) => e.stopPropagation()}
                        className="font-medium text-slate-900 transition-colors group-hover:text-brand dark:text-slate-100 dark:group-hover:text-brand-light"
                      >
                        {job.title}
                      </Link>
                      {job.parsed_skills.length > 0 && (
                        <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                          {job.parsed_skills.slice(0, 4).map((skill) => (
                            <span
                              key={skill}
                              className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[10px] text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                            >
                              {skill}
                            </span>
                          ))}
                          {job.parsed_skills.length > 4 && (
                            <span className="text-[10px] text-slate-400">
                              +{job.parsed_skills.length - 4}
                            </span>
                          )}
                        </div>
                      )}
                    </TableCell>
                    <TableCell className="hidden text-slate-600 md:table-cell dark:text-slate-300">
                      {job.location_constraints ?? "—"}
                    </TableCell>
                    <TableCell>
                      <Badge tone={toneMap[meta.color]}>{meta.label}</Badge>
                    </TableCell>
                    <TableCell className="text-right font-mono tabular-nums text-slate-700 dark:text-slate-200">
                      {job.candidate_count ?? "—"}
                    </TableCell>
                    <TableCell className="hidden pr-5 text-right font-mono text-xs text-slate-400 sm:table-cell">
                      {formatDate(job.created_at)}
                    </TableCell>
                    <TableCell className="px-2">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          type="button"
                          aria-label={`Delete ${job.title}`}
                          title="Delete job"
                          disabled={deleteMutation.isPending}
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDelete(job);
                          }}
                          className="rounded-md p-2 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-600 disabled:opacity-40 dark:hover:bg-red-500/10"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                        <ArrowUpRight className="h-4 w-4 text-slate-300 transition-colors group-hover:text-brand dark:text-slate-600 dark:group-hover:text-brand-light" />
                      </div>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        )}
      </div>
    </div>
  );
}
