"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  BadgeCheck,
  BookOpen,
  Building2,
  ClipboardCheck,
  Download,
  ExternalLink,
  Github,
  Globe,
  GraduationCap,
  HelpCircle,
  Link2,
  Linkedin,
  Loader2,
  Mail,
  MapPin,
  MessageSquareText,
  Phone,
  RefreshCcw,
  Route,
  Send,
  Share2,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Users,
} from "lucide-react";
import {
  fetchCandidateDetail,
  patchCandidate,
  draftOutreachMessage,
  sendOutreach,
  patchJobCandidate,
} from "@/lib/api";
import { isExtensionReady, openLinkedInDraft } from "@/lib/extension-bridge";
import { formatDate, initials as toInitials, cn } from "@/lib/utils";
import {
  CANDIDATE_STATUS_META,
  OUTREACH_STATUS_META,
  type AIBriefing,
  type CandidateJobLink,
  type CandidateStatus,
  type Contact,
  type LinkedInProfile,
  getLinkedInProfile,
} from "@/lib/types";
import { Avatar, avatarColor, IconBtn, Pill } from "@/components/ui/editorial";
import { PriorityBadge } from "@/components/priority-badge";

const statusMeta: Record<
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

const sourceLabel: Record<Contact["source_method"], string> = {
  REGEX: "On their profile",
  GITHUB_COMMIT: "GitHub commit",
  HUNTER_FINDER: "Hunter lookup",
  HUNTER_PATTERN: "Pattern guess",
};

function fitTone(score: number): string {
  if (score >= 80) return "bg-accent-3 text-accent";
  if (score >= 60) return "bg-amber-50 text-amber-700";
  return "bg-canvas text-ink-3";
}

/* ----------------------- profile sheet (left) --------------------- */
// The editorial "resume document": a warm paper sheet on a dotted ground,
// rendering the candidate's real LinkedIn-parsed experience, education and
// skills as a typeset CV rather than a raw data dump.

function ProfileSheet({
  name,
  headline,
  company,
  location,
  about,
  li,
  contacts,
  linkedinUrl,
}: {
  name: string;
  headline: string;
  company: string | null;
  location: string | null;
  about: string;
  li: LinkedInProfile | null;
  contacts: Contact[];
  linkedinUrl: string | null;
}) {
  const exp = li?.experience ?? [];
  const edu = li?.education ?? [];
  const skills = li?.skills ?? [];
  const primaryEmail = contacts[0]?.email ?? "";
  const primaryPhone = contacts.find((c) => c.phone)?.phone ?? "";

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-card">
      {/* doc toolbar */}
      <div className="flex shrink-0 items-center gap-3 border-b border-line-2 px-4 py-2.5">
        <span className="flex items-center gap-1.5 rounded-md bg-canvas px-3 py-1.5 text-[11.5px] font-semibold text-ink">
          <BookOpen className="h-3.5 w-3.5 text-accent" />
          Profile
        </span>
        <span className="text-[11px] text-ink-4">Parsed from LinkedIn</span>
        <div className="ml-auto flex items-center gap-0.5">
          {linkedinUrl && (
            <a href={linkedinUrl} target="_blank" rel="noopener noreferrer">
              <IconBtn title="Open LinkedIn">
                <ExternalLink className="h-4 w-4" />
              </IconBtn>
            </a>
          )}
          <IconBtn title="Download">
            <Download className="h-4 w-4" />
          </IconBtn>
        </div>
      </div>

      {/* paper area */}
      <div className="dot-paper relative flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-[680px] rounded-md bg-white p-10 shadow-lift ring-1 ring-line dark:bg-[#f7f5f0]">
          <div className="flex gap-8 text-stone-700">
            {/* sidebar column */}
            <div className="w-[180px] shrink-0 space-y-7">
              <div className="flex h-14 w-14 items-center justify-center rounded-full bg-[#dfe9e1] font-serif text-lg font-semibold text-[#2a5a4b]">
                {toInitials(name)}
              </div>
              <div>
                <p className="mb-2 text-[9px] font-bold uppercase tracking-[0.14em] text-stone-400">
                  Contact
                </p>
                <div className="space-y-1.5 text-[10.5px] leading-snug text-stone-500">
                  {primaryEmail && <p className="break-all">{primaryEmail}</p>}
                  {primaryPhone && <p>{primaryPhone}</p>}
                  {location && <p>{location}</p>}
                  {linkedinUrl && (
                    <p className="break-all text-stone-400">
                      {linkedinUrl.replace(/^https?:\/\/(www\.)?/, "")}
                    </p>
                  )}
                </div>
              </div>
              {skills.length > 0 && (
                <div>
                  <p className="mb-2 text-[9px] font-bold uppercase tracking-[0.14em] text-stone-400">
                    Skills
                  </p>
                  <div className="flex flex-wrap gap-1">
                    {skills.slice(0, 14).map((s) => (
                      <span
                        key={s}
                        className="rounded-sm bg-stone-100 px-1.5 py-0.5 text-[9px] font-medium text-stone-600"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              {edu.length > 0 && (
                <div>
                  <p className="mb-2 text-[9px] font-bold uppercase tracking-[0.14em] text-stone-400">
                    Education
                  </p>
                  <div className="space-y-3">
                    {edu.map((e, i) => (
                      <div key={i}>
                        <p className="text-[10.5px] font-semibold leading-snug text-stone-700">
                          {e.school || e.degree}
                        </p>
                        {e.degree && e.school && (
                          <p className="mt-0.5 text-[10px] leading-snug text-stone-500">
                            {e.degree}
                          </p>
                        )}
                        {e.period && (
                          <p className="mt-0.5 text-[10px] leading-snug text-stone-400">
                            {e.period}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* main column */}
            <div className="min-w-0 flex-1">
              <h2 className="font-serif text-[26px] font-medium leading-tight tracking-tight text-stone-900">
                {name}
              </h2>
              <p className="mt-1 text-[11.5px] font-medium uppercase tracking-[0.12em] text-[#2a5a4b]">
                {headline || company || "Candidate"}
              </p>
              {about && (
                <p className="mt-4 border-l-2 border-[#d3e3db] pl-3 font-serif text-[13px] italic leading-relaxed text-stone-500">
                  {about.length > 320 ? about.slice(0, 320).trimEnd() + "…" : about}
                </p>
              )}
              {exp.length > 0 && (
                <div className="mt-6">
                  <p className="mb-3 text-[9px] font-bold uppercase tracking-[0.14em] text-stone-400">
                    Experience
                  </p>
                  <div className="space-y-5">
                    {exp.map((e, i) => (
                      <div key={i} className="relative pl-4">
                        <span className="absolute left-0 top-[5px] h-full w-px bg-stone-200" />
                        <span className="absolute left-[-2.5px] top-[5px] h-[5px] w-[5px] rounded-full bg-[#2a5a4b]" />
                        <div className="flex items-baseline justify-between gap-2">
                          <p className="text-[12px] font-semibold text-stone-800">
                            {e.company || "—"}
                          </p>
                          {e.period && (
                            <p className="shrink-0 text-[9.5px] text-stone-400">
                              {e.period}
                            </p>
                          )}
                        </div>
                        <p className="text-[10.5px] font-medium text-stone-500">
                          {e.role}
                          {e.is_current && (
                            <span className="ml-2 rounded-full bg-[#e9f1ed] px-1.5 py-px text-[8.5px] font-semibold uppercase tracking-wide text-[#2a5a4b]">
                              Current
                            </span>
                          )}
                        </p>
                        {e.description && (
                          <p className="mt-1 whitespace-pre-line text-[10.5px] leading-relaxed text-stone-500">
                            {e.description}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {exp.length === 0 && !about && (
                <p className="mt-6 rounded-md border border-dashed border-stone-200 px-4 py-8 text-center text-[11px] text-stone-400">
                  No parsed profile detail yet. It fills in once enrichment
                  finishes reading this candidate&apos;s page.
                </p>
              )}
            </div>
          </div>
        </div>
        <p className="mt-3 text-center text-[10.5px] text-ink-4">
          Parsed by Synergy Scout from public profile data
        </p>
      </div>
    </div>
  );
}

/* ------------------------- overview (right) ----------------------- */

function OverviewTab({
  detail,
  li,
}: {
  detail: import("@/lib/types").CandidateDetail;
  li: LinkedInProfile | null;
}) {
  const rows = [
    detail.contacts[0]?.email && {
      icon: Mail,
      label: "Email",
      value: detail.contacts[0].email,
    },
    detail.contacts.find((c) => c.phone)?.phone && {
      icon: Phone,
      label: "Phone",
      value: detail.contacts.find((c) => c.phone)!.phone!,
    },
    (li?.location || detail.location) && {
      icon: MapPin,
      label: "Location",
      value: li?.location || detail.location!,
    },
    detail.linkedin_url && {
      icon: Link2,
      label: "LinkedIn",
      value: detail.linkedin_url.replace(/^https?:\/\/(www\.)?/, ""),
    },
    detail.current_company && {
      icon: Building2,
      label: "Current company",
      value: detail.current_company,
    },
    li?.connections && {
      icon: Users,
      label: "Network",
      value: `${li.connections.toLocaleString("en-US")} connections`,
    },
  ].filter(Boolean) as { icon: typeof Mail; label: string; value: string }[];

  const skills = li?.skills ?? [];
  const b: AIBriefing | null = detail.ai_briefing;

  return (
    <div className="space-y-6">
      {/* AI summary */}
      <div className="rounded-xl border border-accent-4/60 bg-accent-3/50 p-4">
        <p className="mb-1.5 flex items-center gap-1.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-accent">
          <Sparkles className="h-3.5 w-3.5" />
          AI summary
        </p>
        <p className="text-[13px] leading-relaxed text-ink-2">
          {detail.ai_summary || "No summary yet."}
        </p>
      </div>

      {/* contact grid */}
      {rows.length > 0 && (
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
                <p className="truncate text-[12.5px] font-medium text-ink">
                  {r.value}
                </p>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* fit rationale */}
      <div className="rounded-xl border border-line-2 bg-paper p-4">
        <div className="mb-2 flex items-center justify-between">
          <p className="text-[12px] font-semibold text-ink">Why they fit</p>
          <span
            className={cn(
              "rounded-full px-2.5 py-0.5 text-[11px] font-semibold",
              fitTone(detail.fit_score),
            )}
          >
            {Math.round(detail.fit_score)}% fit
          </span>
        </div>
        <p className="text-[12.5px] leading-relaxed text-ink-2">
          {detail.fit_rationale || "No rationale recorded yet."}
        </p>
      </div>

      {/* skills */}
      {skills.length > 0 && (
        <div>
          <p className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-ink-4">
            Skills
          </p>
          <div className="flex flex-wrap gap-1.5">
            {skills.slice(0, 24).map((s) => (
              <Pill key={s} tone="accent">
                {s}
              </Pill>
            ))}
            {skills.length > 24 && (
              <span className="px-1 py-1 text-[11px] text-ink-4">
                +{skills.length - 24} more
              </span>
            )}
          </div>
        </div>
      )}

      {/* recruiter briefing */}
      {b && (
        <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
          <p className="mb-3 flex items-center gap-1.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-accent">
            <ClipboardCheck className="h-3.5 w-3.5" />
            Recruiter briefing
          </p>
          {b.overview && (
            <p className="mb-4 text-[12.5px] leading-relaxed text-ink-2">
              {b.overview}
            </p>
          )}
          {b.strengths.length > 0 && (
            <div className="mb-3">
              <p className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold text-accent-2">
                <ThumbsUp className="h-3.5 w-3.5" /> Strengths for this role
              </p>
              <ul className="space-y-1">
                {b.strengths.map((s, i) => (
                  <li key={i} className="flex gap-2 text-[12.5px] text-ink-2">
                    <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-accent" />
                    {s}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {b.skills_to_verify.length > 0 && (
            <div className="mb-3">
              <p className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold text-amber-600">
                <BadgeCheck className="h-3.5 w-3.5" /> Skills to verify
              </p>
              <ul className="space-y-1">
                {b.skills_to_verify.map((s, i) => (
                  <li key={i} className="flex gap-2 text-[12.5px] text-ink-2">
                    <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-amber-400" />
                    {s}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {b.screening_questions.length > 0 && (
            <div>
              <p className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold text-accent">
                <HelpCircle className="h-3.5 w-3.5" /> Suggested screening questions
              </p>
              <ol className="space-y-2.5">
                {b.screening_questions.map((q, i) => (
                  <li key={i} className="flex gap-2.5">
                    <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-accent-3 text-[11px] font-semibold text-accent">
                      {i + 1}
                    </span>
                    <div className="min-w-0">
                      <p className="text-[12.5px] font-medium leading-snug text-ink">
                        {q.question}
                      </p>
                      {q.why && (
                        <p className="mt-0.5 text-[11.5px] leading-relaxed text-ink-3">
                          {q.why}
                        </p>
                      )}
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          )}
          {b.gap && (
            <div className="mt-3 flex gap-2 rounded-lg bg-canvas px-3 py-2">
              <ThumbsDown className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-3" />
              <p className="text-[11.5px] leading-relaxed text-ink-2">
                <span className="font-semibold">Watch-out: </span>
                {b.gap}
              </p>
            </div>
          )}
        </div>
      )}

      {/* external links */}
      {(detail.github_url || detail.portfolio_url) && (
        <div className="flex flex-wrap gap-2">
          {detail.github_url && (
            <a
              href={detail.github_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px] font-medium text-ink-2 shadow-card transition-colors hover:border-ink-4/60 hover:text-ink"
            >
              <Github className="h-3.5 w-3.5" /> GitHub
            </a>
          )}
          {detail.portfolio_url && (
            <a
              href={detail.portfolio_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px] font-medium text-ink-2 shadow-card transition-colors hover:border-ink-4/60 hover:text-ink"
            >
              <Globe className="h-3.5 w-3.5" /> Portfolio
            </a>
          )}
        </div>
      )}
    </div>
  );
}

/* -------------------- contacts (right, "Contacts" tab) ------------ */

function ContactsTab({ detail }: { detail: import("@/lib/types").CandidateDetail }) {
  return (
    <div className="space-y-6">
      <div>
        <p className="mb-2.5 flex items-center gap-1.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-ink-4">
          <ShieldCheck className="h-3.5 w-3.5" />
          Verified contact data
        </p>
        <div className="space-y-2">
          {detail.contacts.length === 0 && (
            <p className="rounded-xl border border-dashed border-line px-4 py-8 text-center text-[12px] text-ink-3">
              No contact methods discovered yet.
            </p>
          )}
          {detail.contacts.map((c) => (
            <div
              key={c.id}
              className="flex items-center gap-3 rounded-xl border border-line-2 bg-paper px-4 py-3"
            >
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-canvas text-ink-3">
                <Mail className="h-3.5 w-3.5" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5">
                  <span className="truncate text-[12.5px] font-medium text-ink">
                    {c.email}
                  </span>
                  {c.is_verified ? (
                    <BadgeCheck className="h-4 w-4 shrink-0 text-accent" />
                  ) : (
                    <span className="shrink-0 text-[10px] font-medium text-amber-500">
                      unverified
                    </span>
                  )}
                </div>
                <div className="mt-1 flex items-center gap-2">
                  <Pill tone="neutral">{sourceLabel[c.source_method]}</Pill>
                  <span className="text-[10.5px] tabular-nums text-ink-4">
                    confidence {Math.round(c.confidence_score * 100)}%
                  </span>
                </div>
              </div>
              {c.phone && (
                <span className="hidden shrink-0 text-[11.5px] text-ink-3 sm:block">
                  {c.phone}
                </span>
              )}
            </div>
          ))}
        </div>
      </div>

      {detail.sourcing_trail && (
        <div>
          <p className="mb-2.5 flex items-center gap-1.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-ink-4">
            <Route className="h-3.5 w-3.5" />
            How we found them
          </p>
          <div className="space-y-2 rounded-xl border border-line-2 bg-paper px-4 py-3">
            {[
              { icon: Globe, text: detail.sourcing_trail.search },
              { icon: BookOpen, text: detail.sourcing_trail.fetch },
              { icon: Mail, text: detail.sourcing_trail.contact },
            ].map((row, i) => (
              <div key={i} className="flex items-start gap-2.5">
                <row.icon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-3" />
                <p className="text-[12.5px] leading-relaxed text-ink-2">
                  {row.text}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

/* --------------------- decision (right, "Notes" tab) -------------- */

function DecisionTab({
  note,
  setNote,
  onShortlist,
  onReject,
  pending,
  status,
}: {
  note: string;
  setNote: (v: string) => void;
  onShortlist: () => void;
  onReject: () => void;
  pending: boolean;
  status: CandidateStatus;
}) {
  return (
    <div className="flex h-full flex-col">
      <p className="mb-2.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-ink-4">
        Shortlist note
      </p>
      <div className="rounded-xl border border-line bg-surface p-2 shadow-card transition-all duration-150 focus-within:border-accent focus-within:ring-[3px] focus-within:ring-accent/10">
        <textarea
          value={note}
          onChange={(e) => setNote(e.target.value)}
          rows={4}
          placeholder="Internal note for the hiring team…"
          className="w-full resize-none bg-transparent px-2 pt-1.5 text-[12.5px] text-ink outline-none placeholder:text-ink-4"
        />
      </div>

      <div className="mt-4 rounded-xl border border-line-2 bg-paper p-4">
        <p className="mb-3 text-[12px] font-semibold text-ink">Decision</p>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={onShortlist}
            disabled={pending}
            className={cn(
              "flex flex-1 items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-[12px] font-semibold text-white shadow-sm transition-all duration-150 active:scale-[0.98] disabled:opacity-60",
              status === "SHORTLISTED"
                ? "bg-accent-2"
                : "bg-accent hover:bg-accent-2 hover:shadow-md",
            )}
          >
            {pending ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <ThumbsUp className="h-3.5 w-3.5" />
            )}
            {status === "SHORTLISTED" ? "Shortlisted" : "Shortlist"}
          </button>
          <button
            type="button"
            onClick={onReject}
            disabled={pending}
            className={cn(
              "flex items-center justify-center gap-1.5 rounded-lg border px-4 py-2 text-[12px] font-semibold transition-all duration-150 disabled:opacity-60",
              status === "REJECTED"
                ? "border-rose-200 bg-rose-50 text-rose-600"
                : "border-line bg-surface text-ink-3 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600",
            )}
          >
            <ThumbsDown className="h-3.5 w-3.5" />
            Reject
          </button>
        </div>
      </div>

      <div className="mt-4 flex items-center gap-2 rounded-lg bg-canvas px-3 py-2 text-[11.5px] text-ink-3">
        <Send className="h-3.5 w-3.5" />
        Decisions sync to the pipeline and talent pool instantly.
      </div>
    </div>
  );
}

/* ------------------- reach out (right, "Reach out" tab) ----------- */
// LinkedIn-first outreach for one candidate. The AI drafts the note; the
// browser extension opens their profile and pre-fills it — the USER presses
// Send there, and the extension records it. No email, no auto-send. When the
// extension isn't installed, "I sent it on LinkedIn" logs the send by hand.

function ReachOutTab({
  candidateId,
  candidateName,
  linkedinUrl,
  jobs = [],
}: {
  candidateId: string;
  candidateName: string;
  linkedinUrl: string | null;
  jobs?: CandidateJobLink[];
}) {
  const queryClient = useQueryClient();
  const [jobId, setJobId] = React.useState<string>(jobs[0]?.job_id ?? "");
  const activeLink = jobs.find((j) => j.job_id === jobId) ?? jobs[0];
  const [message, setMessage] = React.useState<string>(
    activeLink?.outreach_message ?? "",
  );
  const [drafting, setDrafting] = React.useState(false);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState("");
  const [notice, setNotice] = React.useState("");
  const [extReady, setExtReady] = React.useState(false);

  // LinkedIn only caps the note when you're NOT yet connected: a connection
  // request note is limited to 200 characters, while a message to an existing
  // connection has no limit. We can't reliably tell degree-of-connection from
  // the scraped profile, so the user picks the mode and we enforce it here.
  const CONNECT_NOTE_LIMIT = 200;
  const [connectMode, setConnectMode] = React.useState(false);
  const overConnectLimit =
    connectMode && message.trim().length > CONNECT_NOTE_LIMIT;

  // The extension announces itself shortly after load; poll briefly on mount.
  React.useEffect(() => {
    const check = () => setExtReady(isExtensionReady());
    check();
    const t = setInterval(check, 1000);
    const stop = setTimeout(() => clearInterval(t), 6000);
    return () => {
      clearInterval(t);
      clearTimeout(stop);
    };
  }, []);

  // When the chosen job changes, load whatever draft it already has.
  React.useEffect(() => {
    setMessage(activeLink?.outreach_message ?? "");
    setError("");
    setNotice("");
  }, [jobId]); // eslint-disable-line react-hooks/exhaustive-deps

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["candidate-detail", candidateId] });
    queryClient.invalidateQueries({ queryKey: ["job-candidates"] });
  };

  if (jobs.length === 0) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 px-6 text-center">
        <MessageSquareText className="h-6 w-6 text-ink-4" />
        <p className="text-[13px] font-semibold text-ink">Not linked to a job yet</p>
        <p className="max-w-xs text-[12px] leading-relaxed text-ink-3">
          Outreach is scoped to a job. Add this person to a job&apos;s pipeline,
          then come back here to draft and send a LinkedIn message.
        </p>
      </div>
    );
  }

  const handleDraft = async () => {
    if (!activeLink) return;
    setDrafting(true);
    setError("");
    setNotice("");
    try {
      // Ask for a 200-char connection note or a full-length message, matching
      // the mode the user picked below the box.
      const res = await draftOutreachMessage(
        activeLink.job_id,
        candidateId,
        connectMode ? "connect" : "message",
      );
      setMessage(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't draft a message.");
    } finally {
      setDrafting(false);
    }
  };

  const handleExtensionSend = async () => {
    if (!activeLink) return;
    const body = message.trim();
    if (!body) {
      setError("Draft a message first.");
      return;
    }
    if (connectMode && body.length > CONNECT_NOTE_LIMIT) {
      setError(
        `Connection notes are capped at ${CONNECT_NOTE_LIMIT} characters — yours is ${body.length}. Trim it, or switch off "Not connected yet" if you're already connected.`,
      );
      return;
    }
    if (!linkedinUrl) {
      setError("No LinkedIn URL on this profile.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await openLinkedInDraft({
        jobId: activeLink.job_id,
        candidateId,
        candidateName,
        profileUrl: linkedinUrl,
        message: body,
      });
      if (result.ok) {
        setNotice(
          "Opened LinkedIn with your message ready. Press Send there — I'll record it.",
        );
      } else {
        setError(result.error ?? "The extension couldn't open LinkedIn.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Extension not available.");
    } finally {
      setBusy(false);
    }
  };

  const handleManualSent = async () => {
    if (!activeLink) return;
    const body = message.trim();
    if (!body) {
      setError("Draft a message first.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await sendOutreach(activeLink.job_id, candidateId, {
        channel: "LINKEDIN",
        body,
      });
      setNotice("Logged — marked as contacted.");
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't record the send.");
    } finally {
      setBusy(false);
    }
  };

  const handleMarkReplied = async () => {
    if (!activeLink) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await patchJobCandidate(activeLink.job_id, candidateId, {
        outreach_status: "RESPONDED",
      });
      setNotice("Marked as replied.");
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't update status.");
    } finally {
      setBusy(false);
    }
  };

  const statusMetaLocal = activeLink
    ? OUTREACH_STATUS_META[activeLink.outreach_status]
    : null;

  return (
    <div className="flex h-full flex-col">
      {jobs.length > 1 && (
        <div className="mb-3">
          <label className="mb-1.5 block text-[10.5px] font-semibold uppercase tracking-[0.12em] text-ink-4">
            For which job
          </label>
          <select
            value={jobId}
            onChange={(e) => setJobId(e.target.value)}
            className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-[12.5px] text-ink outline-none focus:border-accent"
          >
            {jobs.map((j) => (
              <option key={j.job_id} value={j.job_id}>
                {j.job_title}
              </option>
            ))}
          </select>
        </div>
      )}

      {activeLink && statusMetaLocal && (
        <div className="mb-3 flex items-center justify-between gap-2">
          <span className="text-[12px] text-ink-3">
            {jobs.length === 1 ? activeLink.job_title : "Outreach status"}
          </span>
          <span
            className={cn(
              "rounded-full border px-2 py-0.5 text-[10.5px] font-semibold",
              statusMetaLocal.chip,
            )}
          >
            {statusMetaLocal.label}
          </span>
        </div>
      )}

      {extReady ? (
        <div className="mb-3 flex items-start gap-2 rounded-lg border border-accent-4 bg-accent-soft px-3 py-2 text-[11.5px] text-accent">
          <Linkedin className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>
            Extension connected. Your message opens pre-filled on LinkedIn — you
            press Send. It never sends for you.
          </span>
        </div>
      ) : (
        <div className="mb-3 flex items-start gap-2 rounded-lg bg-canvas px-3 py-2 text-[11.5px] text-ink-3">
          <Linkedin className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>
            Install the SynergyScout extension to open profiles pre-filled. Until
            then, draft here and log the send by hand.
          </span>
        </div>
      )}

      {/* Mode selector + draft button. LinkedIn caps a connection-request note
          at 200 characters but lets you message existing connections freely, so
          the user picks which case this is; "Draft with AI" then generates a
          message of the right length and we enforce the cap for connect notes. */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex rounded-lg border border-line bg-canvas p-0.5 text-[11px] font-semibold">
          <button
            type="button"
            onClick={() => setConnectMode(false)}
            className={cn(
              "rounded-md px-2.5 py-1 transition-all",
              !connectMode
                ? "bg-surface text-accent shadow-sm"
                : "text-ink-4 hover:text-ink-2",
            )}
          >
            Message
          </button>
          <button
            type="button"
            onClick={() => setConnectMode(true)}
            className={cn(
              "rounded-md px-2.5 py-1 transition-all",
              connectMode
                ? "bg-surface text-accent shadow-sm"
                : "text-ink-4 hover:text-ink-2",
            )}
          >
            Connection note
          </button>
        </div>
        <button
          type="button"
          onClick={handleDraft}
          disabled={drafting || busy}
          className="flex items-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 py-1.5 text-[11.5px] font-semibold text-ink-2 transition-all hover:border-accent hover:text-accent disabled:opacity-60"
        >
          {drafting ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Sparkles className="h-3.5 w-3.5" />
          )}
          {drafting
            ? "Drafting…"
            : connectMode
              ? "Draft note (≤200)"
              : "Draft with AI"}
        </button>
      </div>

      <p className="mt-1.5 text-[11px] leading-relaxed text-ink-4">
        {connectMode
          ? "For someone you're not connected to yet — LinkedIn limits the note to 200 characters."
          : "For someone you're already connected to — no length limit."}
      </p>

      <div className="mt-2 rounded-xl border border-line bg-surface p-2 shadow-card transition-all focus-within:border-accent focus-within:ring-[3px] focus-within:ring-accent/10">
        <textarea
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          rows={6}
          placeholder={
            connectMode
              ? "A short note (≤200 characters) — or let AI draft one…"
              : "Write a short, personal opener — or let AI draft one…"
          }
          className="w-full resize-none bg-transparent px-2 pt-1.5 text-[12.5px] leading-relaxed text-ink outline-none placeholder:text-ink-4"
        />
      </div>

      {connectMode && (
        <div className="mt-1.5 flex justify-end">
          <span
            className={cn(
              "text-[11px] font-semibold tabular-nums",
              overConnectLimit ? "text-rose-600" : "text-ink-4",
            )}
          >
            {message.trim().length}/{CONNECT_NOTE_LIMIT}
          </span>
        </div>
      )}

      {error && <p className="mt-2 text-[11.5px] text-rose-600">{error}</p>}
      {notice && <p className="mt-2 text-[11.5px] text-accent">{notice}</p>}

      <div className="mt-3 flex flex-col gap-2">
        <button
          type="button"
          onClick={handleExtensionSend}
          disabled={busy || !linkedinUrl || overConnectLimit}
          className="flex items-center justify-center gap-1.5 rounded-lg bg-accent px-3 py-2 text-[12px] font-semibold text-white shadow-sm transition-all hover:bg-accent-2 hover:shadow-md active:scale-[0.98] disabled:opacity-60"
        >
          {busy ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Linkedin className="h-3.5 w-3.5" />
          )}
          Message on LinkedIn
        </button>
        <button
          type="button"
          onClick={handleManualSent}
          disabled={busy}
          className="flex items-center justify-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-2 text-[12px] font-semibold text-ink-2 transition-all hover:border-accent hover:text-accent disabled:opacity-60"
        >
          {busy ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Send className="h-3.5 w-3.5" />
          )}
          I sent it on LinkedIn
        </button>

        <button
          type="button"
          onClick={handleMarkReplied}
          disabled={busy}
          className="flex items-center justify-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-2 text-[12px] font-semibold text-ink-3 transition-all hover:border-ink-4/60 hover:text-ink disabled:opacity-60"
        >
          <RefreshCcw className="h-3.5 w-3.5" />
          Mark as replied
        </button>
      </div>

      <div className="mt-auto flex items-center gap-2 rounded-lg bg-canvas px-3 py-2 text-[11px] text-ink-3">
        <MessageSquareText className="h-3.5 w-3.5 shrink-0" />
        You always press Send yourself on LinkedIn. SynergyScout never sends or
        scrapes in the background.
      </div>
    </div>
  );
}

/* --------------------------- main client -------------------------- */

export default function CandidateDetailClient({ id }: { id: string }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [note, setNote] = React.useState("");
  const [tab, setTab] = React.useState<
    "overview" | "reachout" | "notes" | "contacts"
  >("overview");

  const { data, isLoading, isError } = useQuery({
    queryKey: ["candidate-detail", id],
    queryFn: () => fetchCandidateDetail(id),
    enabled: !!id,
  });

  React.useEffect(() => {
    if (data?.shortlist_note) setNote(data.shortlist_note);
  }, [data?.shortlist_note]);

  const patchMutation = useMutation({
    mutationFn: (payload: Parameters<typeof patchCandidate>[1]) =>
      patchCandidate(id, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(["candidate-detail", id], updated);
      queryClient.invalidateQueries({ queryKey: ["candidates"] });
      queryClient.invalidateQueries({ queryKey: ["job-candidates"] });
    },
  });

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center">
        <span className="flex items-center gap-2 text-sm text-ink-3">
          <Loader2 className="h-4 w-4 animate-spin" /> Loading profile…
        </span>
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="mx-auto max-w-md px-7 py-20 text-center">
        <p className="font-serif text-[20px] text-ink">Candidate unavailable</p>
        <p className="mt-2 text-[13px] text-ink-2">
          We couldn&apos;t load this profile. Check that the backend is running,
          then try again.
        </p>
        <button
          type="button"
          onClick={() => router.back()}
          className="mt-5 inline-flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3 py-2 text-[12.5px] font-semibold text-ink-2 shadow-card transition-all hover:border-ink-4/60 hover:text-ink"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Go back
        </button>
      </div>
    );
  }

  const li = getLinkedInProfile(data.raw_data);
  const status: CandidateStatus = data.status ?? "NEW";
  const meta = statusMeta[status];
  const color = avatarColor(data.full_name);

  const tabs = [
    { id: "overview", label: "Overview" },
    { id: "reachout", label: "Reach out" },
    { id: "contacts", label: "Contacts", count: data.contacts.length },
    { id: "notes", label: "Notes" },
  ] as const;

  const handleShortlist = () =>
    patchMutation.mutate({
      status: "SHORTLISTED",
      shortlist_note: note || undefined,
    });
  const handleReject = () =>
    patchMutation.mutate({
      status: "REJECTED",
      shortlist_note: note || undefined,
    });

  return (
    <div className="mx-auto flex h-full max-w-[1600px] flex-col px-7 py-5">
      {/* top bar */}
      <div className="rise-in flex shrink-0 flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => router.back()}
          className="group flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3 py-2 text-[12.5px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:text-ink"
        >
          <ArrowLeft className="h-3.5 w-3.5 transition-transform duration-200 group-hover:-translate-x-0.5" />
          Back
        </button>
        <span className="hidden text-[12px] text-ink-4 sm:block">
          / Candidates / {data.full_name}
        </span>
        <div className="ml-auto flex items-center gap-2">
          {data.linkedin_url && (
            <a
              href={data.linkedin_url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 py-2 text-[12px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:text-ink"
            >
              <ExternalLink className="h-3.5 w-3.5" /> LinkedIn
            </a>
          )}
          <button
            type="button"
            className="flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 py-2 text-[12px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:text-ink"
          >
            <Share2 className="h-3.5 w-3.5" /> Share
          </button>
          <button
            type="button"
            onClick={handleShortlist}
            disabled={patchMutation.isPending}
            className="flex items-center gap-1.5 rounded-[10px] bg-accent px-3.5 py-2 text-[12px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98] disabled:opacity-60"
          >
            <ThumbsUp className="h-3.5 w-3.5" /> Shortlist
          </button>
        </div>
      </div>

      {/* identity */}
      <div className="rise-in mt-4 flex shrink-0 flex-wrap items-center gap-4 rounded-xl border border-line bg-surface px-5 py-4 shadow-card">
        <Avatar initials={toInitials(data.full_name)} color={color} size="xl" />
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-serif text-[24px] font-medium tracking-tight text-ink">
              {data.full_name}
            </h1>
            <span
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium",
                meta.chip,
              )}
            >
              <span className={cn("h-1.5 w-1.5 rounded-full", meta.dot)} />
              {meta.label}
            </span>
            <span
              className={cn(
                "rounded-full px-2.5 py-0.5 text-[10.5px] font-semibold",
                fitTone(data.fit_score),
              )}
            >
              {Math.round(data.fit_score)}% fit
            </span>
            <PriorityBadge priority={data.outreach_priority} />
          </div>
          <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[12.5px] text-ink-2">
            {data.headline || "—"}
            {data.current_company && (
              <>
                <span className="text-ink-4">·</span>
                <span className="flex items-center gap-1">
                  <Building2 className="h-3 w-3" /> {data.current_company}
                </span>
              </>
            )}
            {(li?.location || data.location) && (
              <>
                <span className="text-ink-4">·</span>
                <span className="flex items-center gap-1">
                  <MapPin className="h-3 w-3" /> {li?.location || data.location}
                </span>
              </>
            )}
            <span className="text-ink-4">·</span>
            <span className="text-ink-3">Added {formatDate(data.created_at)}</span>
          </p>
        </div>
      </div>

      {/* workspace */}
      <div className="mt-4 grid min-h-0 flex-1 grid-cols-1 gap-4 xl:grid-cols-[1.15fr_1fr]">
        <ProfileSheet
          name={data.full_name}
          headline={data.headline}
          company={data.current_company}
          location={li?.location || data.location}
          about={li?.about || data.raw_bio || ""}
          li={li}
          contacts={data.contacts}
          linkedinUrl={data.linkedin_url}
        />

        <div className="flex min-h-0 flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-card">
          <div className="flex shrink-0 items-center gap-1 border-b border-line-2 px-2 pt-2">
            {tabs.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={cn(
                  "relative flex items-center gap-1.5 rounded-t-lg px-3.5 py-2.5 text-[12.5px] font-semibold transition-all duration-150",
                  tab === t.id
                    ? "text-accent"
                    : "text-ink-3 hover:bg-canvas hover:text-ink",
                )}
              >
                {t.label}
                {"count" in t && t.count !== undefined && t.count > 0 && (
                  <span
                    className={cn(
                      "rounded-full px-1.5 text-[10px] leading-4",
                      tab === t.id
                        ? "bg-accent-3 text-accent"
                        : "bg-canvas text-ink-3",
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
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto p-5">
            {tab === "overview" && <OverviewTab detail={data} li={li} />}
            {tab === "reachout" && (
              <ReachOutTab
                candidateId={data.id}
                candidateName={data.full_name}
                linkedinUrl={data.linkedin_url}
                jobs={data.jobs}
              />
            )}
            {tab === "contacts" && <ContactsTab detail={data} />}
            {tab === "notes" && (
              <DecisionTab
                note={note}
                setNote={setNote}
                onShortlist={handleShortlist}
                onReject={handleReject}
                pending={patchMutation.isPending}
                status={status}
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
