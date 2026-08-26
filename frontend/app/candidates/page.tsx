"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  ChevronLeft,
  ChevronRight,
  Filter,
  Loader2,
  MoreHorizontal,
  Search,
  SlidersHorizontal,
  Users,
  Zap,
} from "lucide-react";
import { fetchCandidates } from "@/lib/api";
import { formatDate, initials, cn } from "@/lib/utils";
import type { Candidate, CandidateStatus } from "@/lib/types";
import { Avatar, avatarColor, Chip, Kicker } from "@/components/ui/editorial";
import { PriorityBadge } from "@/components/priority-badge";

const PAGE_SIZE = 25;

type Filter = "all" | CandidateStatus;
type SortKey = "fit" | "priority";

const STATUS_META: Record<
  CandidateStatus,
  { label: string; chip: string; dot: string }
> = {
  NEW: { label: "New", chip: "border-line bg-canvas text-ink-2", dot: "bg-ink-4" },
  SHORTLISTED: {
    label: "Shortlisted",
    chip: "border-accent-4 bg-accent-3 text-accent",
    dot: "bg-accent",
  },
  REJECTED: {
    label: "Rejected",
    chip: "border-rose-200 bg-rose-50 text-rose-600",
    dot: "bg-rose-400",
  },
};

function StatusBadge({ status }: { status: CandidateStatus }) {
  const m = STATUS_META[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium",
        m.chip,
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", m.dot)} />
      {m.label}
    </span>
  );
}

function fitTone(score: number): string {
  if (score >= 80) return "bg-accent-3 text-accent";
  if (score >= 60) return "bg-amber-50 text-amber-700";
  return "bg-canvas text-ink-3";
}

export default function CandidatesPage() {
  const router = useRouter();
  const [filter, setFilter] = React.useState<Filter>("all");
  const [sort, setSort] = React.useState<SortKey>("fit");
  const [query, setQuery] = React.useState("");
  const [page, setPage] = React.useState(0);

  // Debounce the search box so we don't refetch on every keypress.
  const [debounced, setDebounced] = React.useState("");
  React.useEffect(() => {
    const t = setTimeout(() => setDebounced(query), 250);
    return () => clearTimeout(t);
  }, [query]);

  React.useEffect(() => {
    setPage(0);
  }, [debounced, filter, sort]);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["candidates-page", debounced, sort, page],
    queryFn: () =>
      fetchCandidates({
        search: debounced || undefined,
        sort,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
  });

  const all = data?.items ?? [];
  const total = data?.total ?? 0;

  // Status filtering is client-side on the current page (the API filters on
  // fit/contact, not on shortlist status).
  const items =
    filter === "all" ? all : all.filter((c) => (c.status ?? "NEW") === filter);

  const counts = React.useMemo(() => {
    const base: Record<Filter, number> = {
      all: all.length,
      NEW: 0,
      SHORTLISTED: 0,
      REJECTED: 0,
    };
    for (const c of all) base[(c.status ?? "NEW") as CandidateStatus] += 1;
    return base;
  }, [all]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const filters: Filter[] = ["all", "NEW", "SHORTLISTED", "REJECTED"];

  return (
    <div className="mx-auto max-w-[1400px] px-7 py-7">
      {/* header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Kicker>All applicants across roles</Kicker>
          <h1 className="mt-1 font-serif text-[30px] font-medium tracking-tight text-ink">
            Candidates
          </h1>
          <p className="mt-1 text-[13px] text-ink-3">
            {items.length} of {total} candidate{total === 1 ? "" : "s"} shown
          </p>
        </div>
      </div>

      {/* toolbar */}
      <div className="mt-6 flex flex-wrap items-center gap-3">
        <div className="flex flex-wrap gap-2">
          {filters.map((f) => (
            <Chip
              key={f}
              active={filter === f}
              onClick={() => setFilter(f)}
              count={counts[f]}
            >
              {f === "all" ? "All" : STATUS_META[f].label}
            </Chip>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-2">
          {/* Sort: fit vs. who to reach out to next */}
          <div className="flex items-center rounded-[10px] border border-line bg-surface p-0.5 shadow-card">
            <button
              type="button"
              onClick={() => setSort("fit")}
              className={cn(
                "rounded-[8px] px-2.5 py-[5px] text-[12px] font-medium transition-colors",
                sort === "fit"
                  ? "bg-canvas text-ink"
                  : "text-ink-3 hover:text-ink",
              )}
            >
              Best fit
            </button>
            <button
              type="button"
              onClick={() => setSort("priority")}
              className={cn(
                "flex items-center gap-1 rounded-[8px] px-2.5 py-[5px] text-[12px] font-medium transition-colors",
                sort === "priority"
                  ? "bg-canvas text-ink"
                  : "text-ink-3 hover:text-ink",
              )}
            >
              <Zap className="h-3 w-3" />
              Reach out next
            </button>
          </div>
          <div className="flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3 py-[7px] shadow-card transition-all duration-150 focus-within:border-accent focus-within:ring-[3px] focus-within:ring-accent/10 hover:border-ink-4/60">
            <Search className="h-3.5 w-3.5 text-ink-3" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter candidates…"
              className="w-[180px] bg-transparent text-[12.5px] text-ink outline-none placeholder:text-ink-4"
            />
          </div>
          <button
            type="button"
            className="flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 py-[7px] text-[12px] font-medium text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:bg-canvas hover:text-ink"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Columns
          </button>
          <button
            type="button"
            className="flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 py-[7px] text-[12px] font-medium text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:bg-canvas hover:text-ink"
          >
            <Filter className="h-3.5 w-3.5" />
            More filters
          </button>
        </div>
      </div>
      {/* table */}
      <div className="rise-in mt-5 overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        {isLoading ? (
          <div className="flex items-center justify-center gap-2 py-20 text-[13px] text-ink-3">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading candidates…
          </div>
        ) : isError ? (
          <div className="py-20 text-center text-[13px] text-rose-500">
            Failed to load candidates.
          </div>
        ) : (
          <>
            <table className="w-full table-fixed text-left">
              <thead>
                <tr className="border-b border-line-2 bg-paper/60 text-[10.5px] font-semibold uppercase tracking-[0.1em] text-ink-4">
                  <th className="px-5 py-3.5">Candidate</th>
                  <th className="hidden w-[150px] px-4 py-3.5 md:table-cell">Status</th>
                  <th className="hidden w-[90px] px-4 py-3.5 lg:table-cell">Fit</th>
                  <th className="hidden w-[170px] px-4 py-3.5 lg:table-cell">Reach out next</th>
                  <th className="hidden w-[170px] px-4 py-3.5 lg:table-cell">Company</th>
                  <th className="hidden w-[160px] px-4 py-3.5 xl:table-cell">Location</th>
                  <th className="hidden w-[120px] px-4 py-3.5 lg:table-cell">Added</th>
                  <th className="w-12 px-4 py-3.5" />
                </tr>
              </thead>
              <tbody>
                {items.map((c: Candidate) => (
                  <tr
                    key={c.id}
                    onClick={() => router.push(`/candidates/${c.id}`)}
                    className="group cursor-pointer border-b border-line-2/70 transition-colors duration-100 last:border-0 hover:bg-paper"
                  >
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-3">
                        <Avatar
                          initials={initials(c.full_name)}
                          color={avatarColor(c.full_name)}
                          size="md"
                        />
                        <div className="min-w-0">
                          <p className="truncate text-[13px] font-semibold text-ink transition-colors group-hover:text-accent-2">
                            {c.full_name}
                            {c.fit_score >= 90 && (
                              <span className="ml-1.5 text-[10px] text-amber-500">
                                ★
                              </span>
                            )}
                          </p>
                          <p className="truncate text-[11.5px] text-ink-3">
                            {c.headline || "—"}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="hidden px-4 py-3.5 md:table-cell">
                      <StatusBadge
                        status={(c.status ?? "NEW") as CandidateStatus}
                      />
                    </td>
                    <td className="hidden px-4 py-3.5 lg:table-cell">
                      <span
                        className={cn(
                          "rounded-full px-2 py-0.5 text-[10.5px] font-semibold tabular-nums",
                          fitTone(c.fit_score),
                        )}
                      >
                        {Math.round(c.fit_score)}%
                      </span>
                    </td>
                    <td className="hidden px-4 py-3.5 lg:table-cell">
                      {c.outreach_priority ? (
                        <PriorityBadge priority={c.outreach_priority} />
                      ) : (
                        <span className="text-[11.5px] text-ink-4">—</span>
                      )}
                    </td>
                    <td className="hidden truncate px-4 py-3.5 text-[12px] text-ink-2 lg:table-cell">
                      {c.current_company || "—"}
                    </td>
                    <td className="hidden truncate px-4 py-3.5 text-[12px] text-ink-3 xl:table-cell">
                      {c.location || "—"}
                    </td>
                    <td className="hidden whitespace-nowrap px-4 py-3.5 text-[12px] text-ink-3 lg:table-cell">
                      {formatDate(c.created_at)}
                    </td>
                    <td className="px-4 py-3.5">
                      <button
                        type="button"
                        onClick={(e) => e.stopPropagation()}
                        className="flex h-7 w-7 items-center justify-center rounded-lg text-ink-3 opacity-0 transition-all duration-150 hover:bg-canvas hover:text-ink group-hover:opacity-100"
                      >
                        <MoreHorizontal className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            {items.length === 0 && (
              <div className="flex flex-col items-center gap-2 px-5 py-16 text-center">
                <div className="flex h-11 w-11 items-center justify-center rounded-full bg-canvas">
                  <Users className="h-5 w-5 text-ink-4" />
                </div>
                <p className="text-[13px] font-medium text-ink-2">
                  No candidates match these filters.
                </p>
              </div>
            )}

            {/* footer / pagination */}
            <div className="flex items-center justify-between border-t border-line-2 bg-paper/40 px-5 py-3">
              <p className="text-[11.5px] text-ink-3">
                Showing{" "}
                <span className="font-semibold text-ink-2">{items.length}</span>{" "}
                of <span className="font-semibold text-ink-2">{total}</span>{" "}
                candidates
              </p>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={page === 0}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  className="flex h-7 w-7 items-center justify-center rounded-lg border border-line bg-surface text-ink-3 transition-colors hover:border-ink-4/60 hover:text-ink disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                </button>
                <span className="px-2 text-[11.5px] tabular-nums text-ink-2">
                  {page + 1} / {totalPages}
                </span>
                <button
                  type="button"
                  disabled={page + 1 >= totalPages}
                  onClick={() =>
                    setPage((p) => Math.min(totalPages - 1, p + 1))
                  }
                  className="flex h-7 w-7 items-center justify-center rounded-lg border border-line bg-surface text-ink-3 transition-colors hover:border-ink-4/60 hover:text-ink disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
