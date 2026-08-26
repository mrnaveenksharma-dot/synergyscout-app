import { useState } from "react";
import { Briefcase, Building2, Clock, MapPin, MoreHorizontal, Plus, Users } from "lucide-react";
import { cn } from "../utils/cn";
import { JOBS } from "../data/mock";
import { Avatar, PageTitle } from "../components/ui";

const STATUS_STYLES: Record<string, string> = {
  Active: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Paused: "bg-amber-50 text-amber-700 border-amber-200",
  Draft: "bg-stone-100 text-stone-500 border-stone-200",
};

export function JobsView({ onCreateJob }: { onCreateJob: () => void }) {
  const [filter, setFilter] = useState<"All" | "Active" | "Paused" | "Draft">("All");
  const jobs = JOBS.filter((j) => filter === "All" || j.status === filter);

  return (
    <div className="mx-auto max-w-[1400px] px-7 py-7">
      <PageTitle
        kicker="Requisitions & sourcing"
        title="Open positions"
        subtitle="6 requisitions across 5 departments"
        actions={
          <>
            {(["All", "Active", "Paused", "Draft"] as const).map((f) => (
              <button
                key={f}
                onClick={() => setFilter(f)}
                className={cn(
                  "rounded-full border px-3 py-1.5 text-[12px] font-medium transition-all duration-150",
                  filter === f
                    ? "border-accent bg-accent text-white shadow-sm"
                    : "border-line bg-surface text-ink-2 shadow-card hover:border-ink-4/60 hover:bg-canvas"
                )}
              >
                {f}
                <span className="ml-1.5 opacity-70">
                  {f === "All" ? JOBS.length : JOBS.filter((j) => j.status === f).length}
                </span>
              </button>
            ))}
            <button
              onClick={onCreateJob}
              className="flex items-center gap-2 rounded-[10px] bg-accent px-4 py-2 text-[12.5px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]"
            >
              <Plus className="h-4 w-4" />
              New position
            </button>
          </>
        }
      />

      <div className="mt-7 grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {jobs.map((j, i) => (
          <div
            key={j.id}
            style={{ animationDelay: `${i * 50}ms` }}
            className="rise-in group cursor-pointer rounded-xl border border-line bg-surface p-5 shadow-card transition-all duration-200 hover:-translate-y-[3px] hover:border-accent/40 hover:shadow-lift"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-accent-3 text-accent">
                <Briefcase className="h-[18px] w-[18px]" />
              </div>
              <span
                className={cn(
                  "rounded-full border px-2.5 py-0.5 text-[10.5px] font-semibold",
                  STATUS_STYLES[j.status]
                )}
              >
                {j.status}
              </span>
            </div>

            <h3 className="mt-3.5 font-serif text-[18px] font-medium tracking-tight text-ink group-hover:text-accent-2 transition-colors">
              {j.title}
            </h3>
            <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[11.5px] text-ink-3">
              <span className="flex items-center gap-1">
                <Building2 className="h-3 w-3" /> {j.dept}
              </span>
              <span className="flex items-center gap-1">
                <MapPin className="h-3 w-3" /> {j.location}
              </span>
              <span className="flex items-center gap-1">
                <Clock className="h-3 w-3" /> {j.type}
              </span>
            </div>

            <p className="mt-2.5 text-[13px] font-semibold text-ink-2">{j.salary}</p>

            {/* applicant progress */}
            <div className="mt-4">
              <div className="mb-1.5 flex items-center justify-between text-[11px]">
                <span className="flex items-center gap-1.5 font-medium text-ink-2">
                  <Users className="h-3 w-3 text-ink-4" />
                  {j.applicants} applicants
                </span>
                <span className="text-ink-4">open {j.daysOpen}d</span>
              </div>
              <div className="h-1.5 overflow-hidden rounded-full bg-canvas">
                <div
                  className="h-full rounded-full bg-accent transition-all duration-500 group-hover:bg-accent-2"
                  style={{ width: `${Math.min(100, (j.applicants / 60) * 100)}%` }}
                />
              </div>
            </div>

            <div className="mt-4 flex items-center justify-between border-t border-line-2 pt-3.5">
              <div className="flex items-center gap-2">
                <Avatar initials={j.ownerInitials} color={j.ownerColor} size="xs" />
                <span className="text-[11.5px] font-medium text-ink-2">{j.owner}</span>
              </div>
              <button className="flex h-7 w-7 items-center justify-center rounded-lg text-ink-3 opacity-0 transition-all duration-150 hover:bg-canvas hover:text-ink group-hover:opacity-100">
                <MoreHorizontal className="h-4 w-4" />
              </button>
            </div>
          </div>
        ))}

        {/* new job tile */}
        <button
          onClick={onCreateJob}
          className="group flex min-h-[220px] flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-ink-4/40 text-center transition-all duration-200 hover:border-accent/50 hover:bg-accent-3/30"
        >
          <span className="flex h-11 w-11 items-center justify-center rounded-full border border-dashed border-ink-4/50 text-ink-3 transition-all duration-200 group-hover:border-accent group-hover:bg-accent group-hover:text-white">
            <Plus className="h-5 w-5 transition-transform duration-200 group-hover:rotate-90" />
          </span>
          <div>
            <p className="text-[13px] font-semibold text-ink-2 group-hover:text-accent-2 transition-colors">
              Open a new position
            </p>
            <p className="mt-0.5 text-[11.5px] text-ink-3">Draft, share with the team, publish</p>
          </div>
        </button>
      </div>
    </div>
  );
}
