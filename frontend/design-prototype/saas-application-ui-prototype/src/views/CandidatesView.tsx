import { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Filter,
  MoreHorizontal,
  Plus,
  Search,
  SlidersHorizontal,
} from "lucide-react";
import { cn } from "../utils/cn";
import { CANDIDATES, STAGES, stageById, type StageId } from "../data/mock";
import { Avatar, AvatarStack, Chip, PageTitle, StageBadge } from "../components/ui";

const STAGE_FILTERS: ("all" | StageId)[] = ["all", ...STAGES.map((s) => s.id)];

export function CandidatesView({
  onOpen,
  onCreate,
}: {
  onOpen: (id: string) => void;
  onCreate: () => void;
}) {
  const [stage, setStage] = useState<(typeof STAGE_FILTERS)[number]>("all");
  const [query, setQuery] = useState("");

  const filtered = CANDIDATES.filter(
    (c) =>
      (stage === "all" || c.stage === stage) &&
      (c.name + c.role + c.company + c.location)
        .toLowerCase()
        .includes(query.toLowerCase())
  );

  return (
    <div className="mx-auto max-w-[1400px] px-7 py-7">
      <PageTitle
        kicker="All applicants across roles"
        title="Candidates"
        subtitle={`${filtered.length} of ${CANDIDATES.length} candidates shown`}
        actions={
          <button
            onClick={onCreate}
            className="flex items-center gap-2 rounded-[10px] bg-accent px-4 py-2 text-[12.5px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]"
          >
            <Plus className="h-4 w-4" />
            Add candidate
          </button>
        }
      />

      {/* toolbar */}
      <div className="mt-6 flex flex-wrap items-center gap-3">
        <div className="flex flex-wrap gap-2">
          {STAGE_FILTERS.map((s) => (
            <Chip
              key={s}
              active={stage === s}
              onClick={() => setStage(s)}
              count={s === "all" ? CANDIDATES.length : CANDIDATES.filter((c) => c.stage === s).length}
            >
              {s === "all" ? "All stages" : stageById(s).label}
            </Chip>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-2">
          <div className="flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3 py-[7px] shadow-card transition-all duration-150 focus-within:border-accent focus-within:ring-[3px] focus-within:ring-accent/10 hover:border-ink-4/60">
            <Search className="h-3.5 w-3.5 text-ink-3" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter candidates…"
              className="w-[180px] bg-transparent text-[12.5px] outline-none placeholder:text-ink-4"
            />
          </div>
          <button className="flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 py-[7px] text-[12px] font-medium text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:bg-canvas hover:text-ink">
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Columns
          </button>
          <button className="flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 py-[7px] text-[12px] font-medium text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:bg-canvas hover:text-ink">
            <Filter className="h-3.5 w-3.5" />
            More filters
          </button>
        </div>
      </div>

      {/* table */}
      <div className="rise-in mt-5 overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        <table className="w-full text-left">
          <thead>
            <tr className="border-b border-line-2 bg-paper/60 text-[10.5px] font-semibold uppercase tracking-[0.1em] text-ink-4">
              <th className="px-5 py-3.5">Candidate</th>
              <th className="hidden px-4 py-3.5 md:table-cell">Stage</th>
              <th className="hidden px-4 py-3.5 lg:table-cell">Source</th>
              <th className="hidden px-4 py-3.5 lg:table-cell">Applied</th>
              <th className="hidden px-4 py-3.5 xl:table-cell">Team</th>
              <th className="hidden px-4 py-3.5 lg:table-cell">Salary</th>
              <th className="w-12 px-4 py-3.5" />
            </tr>
          </thead>
          <tbody>
            {filtered.map((c) => (
              <tr
                key={c.id}
                onClick={() => onOpen(c.id)}
                className="group cursor-pointer border-b border-line-2/70 transition-colors duration-100 last:border-0 hover:bg-paper"
              >
                <td className="px-5 py-3.5">
                  <div className="flex items-center gap-3">
                    <Avatar initials={c.initials} color={c.color} size="md" />
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-semibold text-ink group-hover:text-accent-2 transition-colors">
                        {c.name}
                        {c.score >= 90 && <span className="ml-1.5 text-[10px] text-amber-500">★</span>}
                      </p>
                      <p className="truncate text-[11.5px] text-ink-3">
                        {c.role} · {c.company}
                      </p>
                    </div>
                  </div>
                </td>
                <td className="hidden px-4 py-3.5 md:table-cell">
                  <StageBadge stage={c.stage} />
                </td>
                <td className="hidden px-4 py-3.5 text-[12px] text-ink-2 lg:table-cell">
                  {c.source}
                </td>
                <td className="hidden px-4 py-3.5 text-[12px] text-ink-3 lg:table-cell">
                  {c.appliedDaysAgo}d ago
                </td>
                <td className="hidden px-4 py-3.5 xl:table-cell">
                  <AvatarStack people={c.interviewers} size="xs" />
                </td>
                <td className="hidden px-4 py-3.5 text-[12px] font-medium tabular-nums text-ink-2 lg:table-cell">
                  {c.salary}
                </td>
                <td className="px-4 py-3.5">
                  <button className="flex h-7 w-7 items-center justify-center rounded-lg text-ink-3 opacity-0 transition-all duration-150 hover:bg-canvas hover:text-ink group-hover:opacity-100">
                    <MoreHorizontal className="h-4 w-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {filtered.length === 0 && (
          <p className="px-5 py-12 text-center text-[13px] text-ink-3">
            No candidates match these filters.
          </p>
        )}

        {/* footer */}
        <div className="flex items-center justify-between border-t border-line-2 bg-paper/40 px-5 py-3">
          <p className="text-[11.5px] text-ink-3">
            Showing <span className="font-semibold text-ink-2">{filtered.length}</span> of{" "}
            <span className="font-semibold text-ink-2">{CANDIDATES.length}</span> candidates
          </p>
          <div className="flex items-center gap-1">
            <button
              className={cn(
                "flex h-7 w-7 items-center justify-center rounded-lg border border-line bg-surface text-ink-3 transition-colors hover:border-ink-4/60 hover:text-ink"
              )}
            >
              <ChevronLeft className="h-3.5 w-3.5" />
            </button>
            <button className="flex h-7 w-7 items-center justify-center rounded-lg bg-accent text-[11px] font-semibold text-white">
              1
            </button>
            <button className="flex h-7 w-7 items-center justify-center rounded-lg text-[11px] font-medium text-ink-3 transition-colors hover:bg-canvas hover:text-ink">
              2
            </button>
            <button className="flex h-7 w-7 items-center justify-center rounded-lg text-[11px] font-medium text-ink-3 transition-colors hover:bg-canvas hover:text-ink">
              3
            </button>
            <button className="flex h-7 w-7 items-center justify-center rounded-lg border border-line bg-surface text-ink-3 transition-colors hover:border-ink-4/60 hover:text-ink">
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
