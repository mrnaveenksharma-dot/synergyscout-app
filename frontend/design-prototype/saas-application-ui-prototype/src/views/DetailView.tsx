import { useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Building2,
  CalendarClock,
  Check,
  ChevronDown,
  Clock,
  Download,
  ExternalLink,
  FileText,
  Link2,
  Mail,
  MapPin,
  MoreHorizontal,
  Paperclip,
  Phone,
  Plus,
  Send,
  Share2,
  Star,
  Video,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { cn } from "../utils/cn";
import { STAGES, type ActivityItem, type Candidate } from "../data/mock";
import { Avatar, AvatarStack, IconBtn, Pill, StageBadge } from "../components/ui";

/* --------------------------- activity icons ----------------------- */

const ACTIVITY_ICONS = {
  plus: Plus,
  mail: Mail,
  note: FileText,
  stage: ArrowRight,
  star: Star,
  calendar: CalendarClock,
} as const;

/* ------------------------------ resume ---------------------------- */

function ResumeDoc({ candidate }: { candidate: Candidate }) {
  const [tab, setTab] = useState<"resume" | "cover">("resume");
  const [zoom, setZoom] = useState(100);

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-card">
      {/* doc toolbar */}
      <div className="flex shrink-0 items-center gap-3 border-b border-line-2 px-4 py-2.5">
        <div className="flex items-center gap-1 rounded-lg bg-canvas p-0.5">
          {(["resume", "cover"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={cn(
                "rounded-md px-3 py-1.5 text-[11.5px] font-semibold capitalize transition-all duration-150",
                tab === t
                  ? "bg-surface text-ink shadow-sm ring-1 ring-line"
                  : "text-ink-3 hover:text-ink"
              )}
            >
              {t === "resume" ? "Resume" : "Cover letter"}
            </button>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-0.5">
          <IconBtn title="Zoom out" onClick={() => setZoom((z) => Math.max(80, z - 10))}>
            <ZoomOut className="h-4 w-4" />
          </IconBtn>
          <span className="w-10 text-center text-[11px] font-medium tabular-nums text-ink-3">
            {zoom}%
          </span>
          <IconBtn title="Zoom in" onClick={() => setZoom((z) => Math.min(130, z + 10))}>
            <ZoomIn className="h-4 w-4" />
          </IconBtn>
          <div className="mx-1 h-4 w-px bg-line" />
          <IconBtn title="Download">
            <Download className="h-4 w-4" />
          </IconBtn>
        </div>
      </div>

      {/* paper area */}
      <div className="dot-paper relative flex-1 overflow-y-auto p-6">
        <div
          className="mx-auto max-w-[660px] rounded-md bg-white p-10 shadow-lift ring-1 ring-line"
          style={{ zoom: zoom / 100 }}
        >
          {tab === "resume" ? (
            <div className="flex gap-8">
              {/* sidebar column */}
              <div className="w-[180px] shrink-0 space-y-7">
                <div className="flex h-14 w-14 items-center justify-center rounded-full bg-[#f4e2d4] font-serif text-lg font-semibold text-[#9a4b2a]">
                  {candidate.initials}
                </div>
                <div>
                  <p className="mb-2 text-[9px] font-bold uppercase tracking-[0.14em] text-stone-400">
                    Contact
                  </p>
                  <div className="space-y-1.5 text-[10.5px] leading-snug text-stone-500">
                    <p>{candidate.email}</p>
                    <p>{candidate.phone}</p>
                    <p>{candidate.location}</p>
                    <p className="text-stone-400">{candidate.linkedin}</p>
                  </div>
                </div>
                <div>
                  <p className="mb-2 text-[9px] font-bold uppercase tracking-[0.14em] text-stone-400">
                    Skills
                  </p>
                  <div className="flex flex-wrap gap-1">
                    {candidate.skills.map((s) => (
                      <span
                        key={s}
                        className="rounded-sm bg-stone-100 px-1.5 py-0.5 text-[9px] font-medium text-stone-600"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
                <div>
                  <p className="mb-2 text-[9px] font-bold uppercase tracking-[0.14em] text-stone-400">
                    Education
                  </p>
                  <p className="text-[10.5px] font-semibold leading-snug text-stone-700">
                    {candidate.education.school}
                  </p>
                  <p className="mt-0.5 text-[10px] leading-snug text-stone-500">
                    {candidate.education.degree}
                    <br />
                    {candidate.education.period}
                  </p>
                </div>
              </div>

              {/* main column */}
              <div className="min-w-0 flex-1">
                <h2 className="font-serif text-[26px] font-medium leading-tight tracking-tight text-stone-900">
                  {candidate.name}
                </h2>
                <p className="mt-1 text-[11.5px] font-medium uppercase tracking-[0.12em] text-[#2a5a4b]">
                  {candidate.title}
                </p>
                <p className="mt-4 border-l-2 border-[#d3e3db] pl-3 font-serif text-[13px] italic leading-relaxed text-stone-500">
                  {candidate.summary}
                </p>
                <div className="mt-6">
                  <p className="mb-3 text-[9px] font-bold uppercase tracking-[0.14em] text-stone-400">
                    Experience
                  </p>
                  <div className="space-y-5">
                    {candidate.experience.map((e) => (
                      <div key={e.company} className="relative pl-4">
                        <span className="absolute left-0 top-[5px] h-full w-px bg-stone-200" />
                        <span className="absolute left-[-2.5px] top-[5px] h-[5px] w-[5px] rounded-full bg-[#2a5a4b]" />
                        <div className="flex items-baseline justify-between gap-2">
                          <p className="text-[12px] font-semibold text-stone-800">{e.company}</p>
                          <p className="shrink-0 text-[9.5px] text-stone-400">{e.period}</p>
                        </div>
                        <p className="text-[10.5px] font-medium text-stone-500">{e.title}</p>
                        <p className="mt-1 text-[10.5px] leading-relaxed text-stone-500">
                          {e.description}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <p className="text-[9px] font-bold uppercase tracking-[0.14em] text-stone-400">
                Cover letter
              </p>
              <p className="text-[11px] font-medium text-stone-500">Dear Meridian team,</p>
              <p className="font-serif text-[14.5px] leading-relaxed text-stone-700">
                {candidate.name.split(" ")[0]} here — I've followed Meridian's work since the Series
                B, and the {candidate.role.toLowerCase()} opening caught my eye immediately. My time
                at {candidate.company} taught me how to{" "}
                <em className="text-[#2a5a4b]">
                  {candidate.experience[0].description.toLowerCase()}
                </em>
                .
              </p>
              <p className="text-[12.5px] leading-relaxed text-stone-600">
                Beyond the day-to-day, I care about building team habits that outlast a single
                quarter — documentation, review rituals, and honest retro cultures. Meridian's
                public design principles read like they were written by the kind of team I want to
                grow with.
              </p>
              <p className="text-[12.5px] leading-relaxed text-stone-600">
                I'd love to walk you through how I'd approach the first ninety days in this role.
                Thank you for considering my application.
              </p>
              <p className="text-[12px] font-semibold text-stone-700">Warm regards,</p>
              <p className="font-serif text-[16px] italic text-stone-800">{candidate.name}</p>
            </div>
          )}
        </div>
        <p className="mt-3 text-center text-[10.5px] text-ink-4">
          Parsed by Meridian · uploaded 3 days ago · PDF, 412 KB
        </p>
      </div>
    </div>
  );
}

/* ------------------------------ overview -------------------------- */

function OverviewTab({ candidate }: { candidate: Candidate }) {
  const stageIdx = STAGES.findIndex((s) => s.id === candidate.stage);
  const rows = [
    { icon: Mail, label: "Email", value: candidate.email },
    { icon: Phone, label: "Phone", value: candidate.phone },
    { icon: MapPin, label: "Location", value: candidate.location },
    { icon: Link2, label: "LinkedIn", value: candidate.linkedin },
    { icon: Building2, label: "Current company", value: `${candidate.title} · ${candidate.company}` },
    { icon: Clock, label: "Experience", value: `${candidate.experienceYears} years` },
    { icon: Star, label: "Source", value: candidate.source },
    { icon: Paperclip, label: "Notice period", value: candidate.notice },
  ];

  return (
    <div className="space-y-6">
      {/* contact grid */}
      <div className="grid grid-cols-1 gap-x-5 gap-y-4 sm:grid-cols-2">
        {rows.map((r) => (
          <div key={r.label} className="flex items-start gap-2.5">
            <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-canvas text-ink-3">
              <r.icon className="h-3 w-3" />
            </span>
            <div className="min-w-0">
              <p className="text-[10.5px] font-medium uppercase tracking-[0.08em] text-ink-4">
                {r.label}
              </p>
              <p className="truncate text-[12.5px] font-medium text-ink">{r.value}</p>
            </div>
          </div>
        ))}
      </div>

      {/* skills */}
      <div>
        <p className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-ink-4">
          Skills
        </p>
        <div className="flex flex-wrap gap-1.5">
          {candidate.skills.map((s) => (
            <Pill key={s} tone="accent" className="cursor-pointer">
              {s}
            </Pill>
          ))}
          <button className="flex items-center gap-1 rounded-full border border-dashed border-ink-4/50 px-2.5 py-1 text-[11px] font-medium text-ink-3 transition-colors hover:border-accent/50 hover:text-accent">
            <Plus className="h-3 w-3" /> Add
          </button>
        </div>
      </div>

      {/* hiring team */}
      <div>
        <p className="mb-2.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-ink-4">
          Hiring team
        </p>
        <div className="flex items-center gap-3">
          <AvatarStack people={candidate.interviewers} size="sm" />
          <div className="text-[11.5px] leading-tight text-ink-3">
            {candidate.interviewers.map((i) => i.name).join(", ")}
          </div>
          <button className="ml-auto flex h-7 w-7 items-center justify-center rounded-lg border border-dashed border-line text-ink-3 transition-colors hover:border-accent/40 hover:text-accent">
            <Plus className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* stage stepper */}
      <div className="rounded-xl border border-line-2 bg-paper p-4">
        <div className="mb-4 flex items-center justify-between">
          <p className="text-[12px] font-semibold text-ink">Pipeline stage</p>
          <StageBadge stage={candidate.stage} />
        </div>
        <div className="flex items-center">
          {STAGES.map((s, i) => {
            const done = i < stageIdx;
            const current = i === stageIdx;
            return (
              <div key={s.id} className="flex flex-1 items-center last:flex-none">
                <div className="flex flex-col items-center gap-1.5">
                  <span
                    className={cn(
                      "flex h-6 w-6 items-center justify-center rounded-full text-[10px] font-bold transition-all",
                      done && "bg-accent text-white",
                      current && "bg-accent text-white ring-4 ring-accent/15",
                      !done && !current && "bg-canvas text-ink-3 ring-1 ring-line"
                    )}
                  >
                    {done ? <Check className="h-3 w-3" /> : i + 1}
                  </span>
                  <span
                    className={cn(
                      "text-[9.5px] font-medium",
                      current ? "text-accent" : done ? "text-ink-2" : "text-ink-4"
                    )}
                  >
                    {s.label}
                  </span>
                </div>
                {i < STAGES.length - 1 && (
                  <div
                    className={cn(
                      "mx-1 mb-5 h-[2px] flex-1 rounded-full",
                      i < stageIdx ? "bg-accent" : "bg-line"
                    )}
                  />
                )}
              </div>
            );
          })}
        </div>
        <div className="mt-4 flex gap-2">
          <button className="flex-1 rounded-lg bg-accent px-3 py-2 text-[12px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]">
            Advance to {STAGES[Math.min(stageIdx + 1, STAGES.length - 1)].label}
            <ArrowRight className="ml-1.5 inline h-3.5 w-3.5" />
          </button>
          <button className="rounded-lg border border-line bg-surface px-3 py-2 text-[12px] font-semibold text-ink-3 transition-all duration-150 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600">
            Reject
          </button>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------- notes ---------------------------- */

function NotesTab({ candidate }: { candidate: Candidate }) {
  const [note, setNote] = useState("");
  return (
    <div className="flex h-full flex-col">
      <div className="space-y-4">
        {candidate.notes.map((n) => (
          <div key={n.time + n.author} className="flex gap-3">
            <Avatar initials={n.initials} color={n.color} size="sm" />
            <div className="min-w-0 flex-1 rounded-xl rounded-tl-sm border border-line-2 bg-paper px-4 py-3">
              <div className="mb-1 flex items-baseline gap-2">
                <p className="text-[12.5px] font-semibold text-ink">{n.author}</p>
                <p className="text-[10.5px] text-ink-4">{n.time}</p>
              </div>
              <p className="text-[12.5px] leading-relaxed text-ink-2">{n.body}</p>
            </div>
          </div>
        ))}
        {candidate.notes.length === 0 && (
          <p className="rounded-xl border border-dashed border-line px-4 py-8 text-center text-[12px] text-ink-3">
            No notes yet — leave the first one for the team.
          </p>
        )}
      </div>

      <div className="mt-5 rounded-xl border border-line bg-surface p-2 shadow-card transition-all duration-150 focus-within:border-accent focus-within:ring-[3px] focus-within:ring-accent/10">
        <textarea
          value={note}
          onChange={(e) => setNote(e.target.value)}
          rows={2}
          placeholder="Share an update with the team…"
          className="w-full resize-none bg-transparent px-2 pt-1.5 text-[12.5px] text-ink outline-none placeholder:text-ink-4"
        />
        <div className="flex items-center justify-between border-t border-line-2 px-2 pb-1.5 pt-2">
          <div className="flex items-center gap-1">
            <IconBtn title="Attach" className="h-7 w-7">
              <Paperclip className="h-3.5 w-3.5" />
            </IconBtn>
            <IconBtn title="Mention" className="h-7 w-7">
              <Star className="h-3.5 w-3.5" />
            </IconBtn>
          </div>
          <button
            className={cn(
              "flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[11.5px] font-semibold transition-all duration-150",
              note.trim()
                ? "bg-accent text-white shadow-sm hover:bg-accent-2"
                : "cursor-default bg-canvas text-ink-4"
            )}
          >
            <Send className="h-3 w-3" />
            Post note
          </button>
        </div>
      </div>
    </div>
  );
}

/* ---------------------------- interviews --------------------------- */

function InterviewsTab({ candidate }: { candidate: Candidate }) {
  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <p className="text-[12px] font-semibold text-ink">Scheduled rounds</p>
        <button className="flex items-center gap-1.5 rounded-lg bg-accent px-3 py-1.5 text-[11.5px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]">
          <CalendarClock className="h-3.5 w-3.5" />
          Schedule interview
        </button>
      </div>

      {(candidate.interviews ?? []).map((iv) => (
        <div
          key={iv.date + iv.time}
          className="group rounded-xl border border-line bg-surface p-4 shadow-card transition-all duration-150 hover:border-accent/40 hover:shadow-lift"
        >
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 flex-col items-center justify-center rounded-lg bg-accent-3 text-accent">
              <p className="text-[9px] font-bold uppercase leading-3">Jun</p>
              <p className="font-serif text-[15px] font-semibold leading-4">
                {iv.date.match(/\d+/)?.[0]}
              </p>
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-[13px] font-semibold text-ink">{iv.type}</p>
              <p className="text-[11.5px] text-ink-3">
                {iv.date} · {iv.time} · {iv.location}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <span className="flex items-center gap-1.5 rounded-full bg-canvas px-2.5 py-1 text-[10.5px] font-medium text-ink-2">
                <Video className="h-3 w-3" />
                {iv.location.includes("Meet") ? "Video" : "In person"}
              </span>
              <MoreHorizontal className="h-4 w-4 cursor-pointer text-ink-3 opacity-0 transition-opacity group-hover:opacity-100" />
            </div>
          </div>
          <div className="mt-3 flex items-center gap-2 border-t border-line-2 pt-3 text-[11.5px] text-ink-3">
            <Avatar initials={iv.interviewer.split(" ").map((w) => w[0]).join("")} color="sage" size="xs" />
            Interviewer: <span className="font-medium text-ink-2">{iv.interviewer}</span>
            <span className="ml-auto rounded-md bg-amber-50 px-2 py-0.5 text-[10.5px] font-semibold text-amber-600">
              Confirmed
            </span>
          </div>
        </div>
      ))}

      {!candidate.interviews && (
        <p className="rounded-xl border border-dashed border-line px-4 py-8 text-center text-[12px] text-ink-3">
          No interviews scheduled yet.
        </p>
      )}

      {/* feedback */}
      <div>
        <p className="mb-2.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-ink-4">
          Feedback
        </p>
        <div className="space-y-3">
          {[
            { area: "Role alignment", score: 88, color: "bg-accent" },
            { area: "Communication", score: 92, color: "bg-accent" },
            { area: "Craft depth", score: 74, color: "bg-amber-400" },
          ].map((f) => (
            <div key={f.area} className="flex items-center gap-3">
              <p className="w-32 shrink-0 text-[11.5px] font-medium text-ink-2">{f.area}</p>
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-canvas">
                <div
                  className={cn("h-full rounded-full transition-all duration-500", f.color)}
                  style={{ width: `${f.score}%` }}
                />
              </div>
              <p className="w-8 text-right text-[11px] font-semibold tabular-nums text-ink-2">
                {f.score}
              </p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/* ------------------------------ activity -------------------------- */

function ActivityTab({ candidate }: { candidate: Candidate }) {
  const items: ActivityItem[] = candidate.activity;
  return (
    <div className="relative pl-1">
      {items.map((a, i) => {
        const Icon = ACTIVITY_ICONS[a.icon];
        return (
          <div key={i} className="relative flex gap-3.5 pb-6 last:pb-0">
            {i < items.length - 1 && (
              <span className="absolute left-[13px] top-7 h-full w-px bg-line" />
            )}
            <span
              className={cn(
                "z-10 flex h-7 w-7 shrink-0 items-center justify-center rounded-full ring-4 ring-surface",
                i === 0 ? "bg-accent-3 text-accent" : "bg-canvas text-ink-3"
              )}
            >
              <Icon className="h-3 w-3" />
            </span>
            <div className="min-w-0 flex-1 pt-0.5">
              <p className="text-[12.5px] font-medium leading-snug text-ink">{a.text}</p>
              <p className="mt-0.5 text-[10.5px] text-ink-4">{a.time}</p>
            </div>
          </div>
        );
      })}
    </div>
  );
}

/* ------------------------------ detail ---------------------------- */

export function DetailView({
  candidate,
  onBack,
  onOpen,
}: {
  candidate: Candidate;
  onBack: () => void;
  onOpen: (id: string) => void;
}) {
  const [tab, setTab] = useState<"overview" | "notes" | "interviews" | "activity">("overview");

  const tabs = [
    { id: "overview", label: "Overview", count: undefined },
    { id: "notes", label: "Notes", count: candidate.notes.length },
    { id: "interviews", label: "Interviews", count: candidate.interviews?.length ?? 0 },
    { id: "activity", label: "Activity", count: undefined },
  ] as const;

  return (
    <div className="mx-auto flex h-full max-w-[1600px] flex-col px-7 py-5">
      {/* top bar */}
      <div className="rise-in flex shrink-0 items-center gap-3">
        <button
          onClick={onBack}
          className="group flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3 py-2 text-[12.5px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:text-ink"
        >
          <ArrowLeft className="h-3.5 w-3.5 transition-transform duration-200 group-hover:-translate-x-0.5" />
          Back to pipeline
        </button>
        <span className="hidden text-[12px] text-ink-4 sm:block">
          / Candidates / {candidate.name}
        </span>
        <div className="ml-auto flex items-center gap-2">
          <button className="flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 py-2 text-[12px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:text-ink">
            <Download className="h-3.5 w-3.5" />
            Export
          </button>
          <button className="flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 py-2 text-[12px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:text-ink">
            <Share2 className="h-3.5 w-3.5" />
            Share
          </button>
          <button className="flex items-center gap-1.5 rounded-[10px] bg-accent px-3.5 py-2 text-[12px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]">
            <CalendarClock className="h-3.5 w-3.5" />
            Schedule interview
          </button>
          <IconBtn title="More" className="h-9 w-9 border border-line bg-surface shadow-card hover:border-ink-4/60">
            <MoreHorizontal className="h-4 w-4" />
          </IconBtn>
        </div>
      </div>

      {/* identity */}
      <div className="rise-in mt-4 flex shrink-0 flex-wrap items-center gap-4 rounded-xl border border-line bg-surface px-5 py-4 shadow-card">
        <Avatar initials={candidate.initials} color={candidate.color} size="xl" />
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-serif text-[24px] font-medium tracking-tight text-ink">
              {candidate.name}
            </h1>
            <StageBadge stage={candidate.stage} />
            <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[10.5px] font-semibold text-amber-700">
              {candidate.score}% fit
            </span>
          </div>
          <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[12.5px] text-ink-2">
            {candidate.role}
            <span className="text-ink-4">·</span>
            <span className="flex items-center gap-1">
              <Building2 className="h-3 w-3" /> {candidate.company}
            </span>
            <span className="text-ink-4">·</span>
            <span className="flex items-center gap-1">
              <MapPin className="h-3 w-3" /> {candidate.location}
            </span>
            <span className="text-ink-4">·</span>
            <span className="text-ink-3">
              Applied {candidate.appliedDaysAgo}d ago · {candidate.salary} expected
            </span>
          </p>
        </div>
        <div className="ml-auto flex flex-col items-end gap-1">
          <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-4">
            Interviewers
          </p>
          <AvatarStack people={candidate.interviewers} size="sm" />
        </div>
      </div>

      {/* workspace */}
      <div className="mt-4 grid min-h-0 flex-1 grid-cols-1 gap-4 xl:grid-cols-[1.15fr_1fr]">
        {/* document */}
        <ResumeDoc candidate={candidate} />

        {/* info panel */}
        <div className="flex min-h-0 flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-card">
          <div className="flex shrink-0 items-center gap-1 border-b border-line-2 px-2 pt-2">
            {tabs.map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={cn(
                  "relative flex items-center gap-1.5 rounded-t-lg px-3.5 py-2.5 text-[12.5px] font-semibold transition-all duration-150",
                  tab === t.id ? "text-accent" : "text-ink-3 hover:bg-canvas hover:text-ink"
                )}
              >
                {t.label}
                {t.count !== undefined && t.count > 0 && (
                  <span
                    className={cn(
                      "rounded-full px-1.5 text-[10px] leading-4",
                      tab === t.id ? "bg-accent-3 text-accent" : "bg-canvas text-ink-3"
                    )}
                  >
                    {t.count}
                  </span>
                )}
                {tab === t.id && (
                  <span className="absolute inset-x-3 -bottom-px h-[2px] rounded-full bg-accent" />
                )}
              </button>
            ))}
            <div className="ml-auto flex items-center gap-1 pb-1.5">
              <IconBtn title="Expand">
                <ExternalLink className="h-3.5 w-3.5" />
              </IconBtn>
              <IconBtn title="Close">
                <X className="h-3.5 w-3.5" />
              </IconBtn>
            </div>
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto p-5">
            {tab === "overview" && <OverviewTab candidate={candidate} />}
            {tab === "notes" && <NotesTab candidate={candidate} />}
            {tab === "interviews" && <InterviewsTab candidate={candidate} />}
            {tab === "activity" && <ActivityTab candidate={candidate} />}
          </div>
        </div>
      </div>

      {/* related footer strip */}
      <div className="mt-4 flex shrink-0 items-center gap-3 rounded-xl border border-line bg-surface px-4 py-3 shadow-card">
        <BookOpen className="h-4 w-4 text-ink-3" />
        <p className="text-[12px] text-ink-2">
          <span className="font-semibold text-ink">Similar profiles</span> — candidates who match
          this role's skill set
        </p>
        <div className="ml-auto flex items-center gap-1.5">
          {[
            { id: "marcus-chen", name: "Marcus Chen", initials: "MC", color: "slate" },
            { id: "jonas-weber", name: "Jonas Weber", initials: "JW", color: "sage" },
            { id: "kenji-nakamura", name: "Kenji Nakamura", initials: "KN", color: "teal" },
          ].map((s) => (
            <button
              key={s.id}
              onClick={() => onOpen(s.id)}
              title={s.name}
              className="transition-transform duration-150 hover:-translate-y-0.5"
            >
              <Avatar initials={s.initials} color={s.color} size="sm" ring />
            </button>
          ))}
          <button className="ml-1 flex h-8 items-center gap-1 rounded-lg border border-line bg-surface px-2.5 text-[11.5px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:text-ink">
            View all
            <ChevronDown className="h-3 w-3" />
          </button>
        </div>
      </div>
    </div>
  );
}
