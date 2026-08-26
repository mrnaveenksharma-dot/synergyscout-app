import { useState } from "react";
import {
  ArrowUpRight,
  Briefcase,
  CalendarClock,
  CalendarDays,
  Clock,
  Download,
  MapPin,
  MoreHorizontal,
  Plus,
  Timer,
  TrendingDown,
  TrendingUp,
  Trophy,
  Users,
} from "lucide-react";
import { cn } from "../utils/cn";
import { CANDIDATES, KPI, STAGES, stageById, type Candidate, type StageId } from "../data/mock";
import { Avatar, AvatarStack, Chip, Kicker, PageTitle } from "../components/ui";

/* ------------------------------ KPI row ---------------------------- */

function KpiRow() {
  const icons = [Users, CalendarDays, Trophy, Timer];
  return (
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      {KPI.map((k, i) => {
        const Icon = icons[i];
        return (
          <div
            key={k.label}
            className="group cursor-pointer rounded-xl border border-line bg-surface p-4 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-ink-4/50 hover:shadow-lift"
          >
            <div className="flex items-start justify-between">
              <p className="text-[11.5px] font-medium text-ink-3">{k.label}</p>
              <span
                className={cn(
                  "flex h-7 w-7 items-center justify-center rounded-lg transition-colors duration-200",
                  k.up ? "bg-accent-3 text-accent" : "bg-amber-50 text-amber-600",
                  "group-hover:scale-105"
                )}
              >
                <Icon className="h-3.5 w-3.5" />
              </span>
            </div>
            <div className="mt-2 flex items-baseline gap-2.5">
              <p className="font-serif text-[26px] font-medium leading-none tracking-tight text-ink">
                {k.value}
              </p>
              <span
                className={cn(
                  "flex items-center gap-1 text-[11px] font-medium",
                  k.up ? "text-emerald-600" : "text-amber-600"
                )}
              >
                {k.up ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
                {k.delta}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}

/* ---------------------------- kanban card -------------------------- */

function KanbanCard({
  candidate,
  onOpen,
  index,
}: {
  candidate: Candidate;
  onOpen: (id: string) => void;
  index: number;
}) {
  const s = stageById(candidate.stage);
  const footer =
    candidate.stage === "interview"
      ? { icon: CalendarClock, text: candidate.interviewDate }
      : candidate.stage === "offer"
        ? { icon: Trophy, text: candidate.offerAmount }
        : candidate.stage === "hired"
          ? { icon: Trophy, text: candidate.offerAmount ?? "Signed" }
          : { icon: Clock, text: `Applied ${candidate.appliedDaysAgo}d ago` };

  return (
    <button
      onClick={() => onOpen(candidate.id)}
      style={{ animationDelay: `${index * 40}ms` }}
      className="rise-in group relative w-full rounded-xl border border-line bg-surface p-4 text-left shadow-card transition-all duration-200 hover:-translate-y-[3px] hover:border-accent/40 hover:shadow-lift active:translate-y-0"
    >
      {/* hover accent bar */}
      <span className="absolute inset-x-0 top-0 h-[3px] rounded-t-xl bg-transparent transition-colors duration-200 group-hover:bg-accent" />

      <div className="flex items-start gap-3">
        <Avatar initials={candidate.initials} color={candidate.color} size="md" />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <p className="truncate text-[13.5px] font-semibold text-ink group-hover:text-accent-2 transition-colors">
              {candidate.name}
            </p>
            {candidate.score >= 90 && (
              <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-amber-50 text-[9px] text-amber-500">
                ★
              </span>
            )}
          </div>
          <p className="mt-0.5 truncate text-[12px] text-ink-2">{candidate.role}</p>
          <p className="mt-0.5 flex items-center gap-1 truncate text-[11px] text-ink-3">
            <Briefcase className="h-3 w-3 shrink-0" />
            {candidate.company} · <MapPin className="h-3 w-3 shrink-0" />
            {candidate.location}
          </p>
        </div>
        <span className="opacity-0 transition-opacity duration-150 group-hover:opacity-100">
          <MoreHorizontal className="h-4 w-4 text-ink-3" />
        </span>
      </div>

      {/* skills */}
      <div className="mt-3 flex flex-wrap gap-1.5">
        {candidate.skills.slice(0, 3).map((sk) => (
          <span
            key={sk}
            className="rounded-md bg-canvas px-2 py-0.5 text-[10.5px] font-medium text-ink-2 transition-colors duration-150 group-hover:bg-accent-3/70 group-hover:text-accent-2"
          >
            {sk}
          </span>
        ))}
        <span className="rounded-md px-1.5 py-0.5 text-[10.5px] font-medium text-ink-4">
          {candidate.salary}
        </span>
      </div>

      {/* footer */}
      <div className="mt-3.5 flex items-center justify-between border-t border-line-2 pt-3">
        <div className="flex items-center gap-3.5">
          <span className="flex items-center gap-1.5 text-[11px] text-ink-3">
            <footer.icon className="h-3.5 w-3.5 text-ink-4" />
            {footer.text}
          </span>
          <span className="hidden items-center gap-1 text-[11px] text-ink-3 lg:flex">
            <span className={cn("h-1.5 w-1.5 rounded-full", s.dot)} />
            {candidate.source.split("·")[0].trim()}
          </span>
        </div>
        <AvatarStack people={candidate.interviewers} size="xs" />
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
  stage: StageId;
  candidates: Candidate[];
  onOpen: (id: string) => void;
}) {
  const s = stageById(stage);
  return (
    <div className="flex w-[292px] shrink-0 flex-col">
      {/* header */}
      <div className="mb-3 flex items-center gap-2 px-1">
        <span className={cn("h-2 w-2 rounded-full", s.dot)} />
        <h3 className="text-[13px] font-semibold text-ink">{s.label}</h3>
        <span className="rounded-full bg-white px-2 py-0.5 text-[10.5px] font-semibold text-ink-3 ring-1 ring-line">
          {candidates.length}
        </span>
        <span className="ml-auto hidden text-[10.5px] text-ink-4 xl:block">{s.hint}</span>
        <button
          className="ml-1 flex h-6 w-6 items-center justify-center rounded-md text-ink-3 transition-colors duration-150 hover:bg-white hover:text-accent hover:ring-1 hover:ring-line"
          title={`Add to ${s.label}`}
        >
          <Plus className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* cards */}
      <div className="flex-1 space-y-3 overflow-y-auto rounded-xl bg-canvas/70 p-2.5 pt-2 ring-1 ring-line-2/70">
        {candidates.map((c, i) => (
          <KanbanCard key={c.id} candidate={c} onOpen={onOpen} index={i} />
        ))}

        {/* ghost add tile */}
        <button className="group flex w-full items-center justify-center gap-2 rounded-xl border border-dashed border-transparent px-3 py-3.5 text-[11.5px] font-medium text-ink-4 transition-all duration-150 hover:border-ink-4/40 hover:bg-white/60 hover:text-ink-3">
          <Plus className="h-3.5 w-3.5 transition-transform duration-200 group-hover:rotate-90" />
          Drop candidate here
        </button>
      </div>
    </div>
  );
}

/* ------------------------------ view ------------------------------- */

export function DashboardView({ onOpen }: { onOpen: (id: string) => void }) {
  const [jobFilter, setJobFilter] = useState("all");

  return (
    <div className="mx-auto max-w-[1560px] px-7 py-7">
      <PageTitle
        kicker="Northstar Inc. · Summer '26 intake"
        title="Hiring pipeline"
        subtitle="14 candidates in flight across 5 open requisitions"
        actions={
          <>
            <Chip active={jobFilter === "all"} onClick={() => setJobFilter("all")}>
              All roles
            </Chip>
            <Chip active={jobFilter === "mine"} onClick={() => setJobFilter("mine")}>
              My roles
            </Chip>
            <button className="flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3.5 py-[7px] text-[12px] font-medium text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:bg-canvas hover:text-ink">
              <Download className="h-3.5 w-3.5" />
              Export
            </button>
          </>
        }
      />

      <div className="mt-6">
        <KpiRow />
      </div>

      {/* board */}
      <div className="mt-6 flex gap-4 overflow-x-auto pb-4">
        {STAGES.map((stage) => (
          <Column
            key={stage.id}
            stage={stage.id}
            candidates={CANDIDATES.filter((c) => c.stage === stage.id)}
            onOpen={onOpen}
          />
        ))}
        <div className="flex w-[200px] shrink-0 flex-col justify-center pr-2">
          <div className="rounded-xl border border-dashed border-ink-4/40 p-5 text-center">
            <Kicker className="mb-1">A new stage?</Kicker>
            <p className="text-[11.5px] leading-relaxed text-ink-3">
              Customise your pipeline with stages like <em>Take-home test</em> or{" "}
              <em>Final round</em>.
            </p>
            <button className="mx-auto mt-3 flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[11.5px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-accent/40 hover:text-accent">
              <Plus className="h-3.5 w-3.5" />
              Add stage
            </button>
          </div>
        </div>
      </div>

      {/* live feed strip */}
      <div className="mt-2 flex items-center gap-3 rounded-xl border border-line bg-surface px-4 py-3 shadow-card">
        <span className="relative flex h-2 w-2">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
        </span>
        <p className="truncate text-[12px] text-ink-2">
          <span className="font-semibold text-ink">Amelia Hart</span> applied for Senior Product
          Designer 3 days ago ·{" "}
          <span className="font-semibold text-ink">Noah Kim</span> signed his offer last week
        </p>
        <button className="ml-auto flex shrink-0 items-center gap-1 text-[12px] font-semibold text-accent transition-colors hover:text-accent-2">
          View activity
          <ArrowUpRight className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}
