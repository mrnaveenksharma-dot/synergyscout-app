"use client";

import * as React from "react";
import {
  ExternalLink,
  Linkedin,
  Loader2,
  Mail,
  MessageSquarePlus,
  Phone,
  Search,
  SearchX,
  ShieldCheck,
  Send,
} from "lucide-react";
import { cn } from "@/lib/utils";
import {
  captureReply,
  draftOutreachMessage,
  fetchEnrollment,
  sendOutreach,
} from "@/lib/api";
import { isExtensionReady, openLinkedInDraft } from "@/lib/extension-bridge";
import {
  OUTREACH_STATUS_META,
  OUTREACH_STATUSES,
  type OutreachEnrollment,
  type OutreachReplyResult,
  type OutreachStatus,
} from "@/lib/types";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { initials } from "@/lib/utils";
import type { JobCandidate } from "@/lib/types";
import type { JobTabProps } from "./types";

function ChannelRow({ candidate }: { candidate: JobCandidate }) {
  const items = [];
  if (candidate.linkedin_url) {
    items.push(
      <a
        key="li"
        href={candidate.linkedin_url}
        target="_blank"
        rel="noreferrer"
        className="inline-flex items-center gap-1.5 rounded-md border border-blue-200 bg-blue-50 px-2 py-1 text-xs font-medium text-blue-700 hover:bg-blue-100 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-400 dark:hover:bg-blue-500/20"
      >
        <Linkedin className="h-3.5 w-3.5" />
        Open on LinkedIn
        <ExternalLink className="h-3 w-3" />
      </a>,
    );
  } else {
    items.push(
      <span key="li" className="inline-flex items-center gap-1.5 rounded-md border border-line px-2 py-1 text-xs text-muted dark:border-line">
        <Linkedin className="h-3.5 w-3.5" />
        No LinkedIn
      </span>,
    );
  }
  if (candidate.has_verified_email) {
    items.push(
      <span key="em" className="inline-flex items-center gap-1.5 rounded-md border border-emerald-200 bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400">
        <ShieldCheck className="h-3.5 w-3.5" />
        Email verified
      </span>,
    );
  } else if (candidate.has_email) {
    items.push(
      <span key="em" className="inline-flex items-center gap-1.5 rounded-md border border-amber-200 bg-amber-50 px-2 py-1 text-xs font-medium text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-400">
        <Mail className="h-3.5 w-3.5" />
        Email unverified
      </span>,
    );
  }
  if (candidate.has_phone) {
    items.push(
      <span key="ph" className="inline-flex items-center gap-1.5 rounded-md border border-line px-2 py-1 text-xs text-ink-soft dark:border-line dark:text-muted">
        <Phone className="h-3.5 w-3.5" />
        Phone
      </span>,
    );
  }
  return <div className="flex flex-wrap items-center gap-1.5">{items}</div>;
}

// A small status line for where the candidate is in the follow-up cadence.
function CadenceChip({ enrollment }: { enrollment: OutreachEnrollment | null }) {
  if (!enrollment) return null;
  const map: Record<OutreachEnrollment["state"], { label: string; cls: string }> = {
    ACTIVE: {
      label: enrollment.next_send_at
        ? `Follow-up ${enrollment.step_index + 1} scheduled`
        : "Follow-up active",
      cls: "border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-300",
    },
    PAUSED: {
      label: "Follow-up due — needs you",
      cls: "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-300",
    },
    STOPPED: {
      label:
        enrollment.stop_reason === "DECLINED"
          ? "Stopped — they declined"
          : "Stopped — they replied",
      cls: "border-line bg-canvas text-ink-soft dark:border-line dark:bg-canvas dark:text-muted",
    },
    COMPLETED: {
      label: "Follow-ups complete",
      cls: "border-line bg-canvas text-ink-soft dark:border-line dark:bg-canvas dark:text-muted",
    },
  };
  const m = map[enrollment.state];
  const when = enrollment.next_send_at
    ? ` · ${new Date(enrollment.next_send_at).toLocaleDateString()}`
    : "";
  return (
    <span className={cn("inline-flex items-center gap-1 rounded border px-1.5 py-px text-[10px] font-medium", m.cls)}>
      {m.label}
      {enrollment.state === "ACTIVE" ? when : ""}
    </span>
  );
}

export function OutreachTab({ job, candidates, onPatch }: JobTabProps) {
  const [search, setSearch] = React.useState("");
  const [drafting, setDrafting] = React.useState<Record<string, boolean>>({});
  const [messages, setMessages] = React.useState<Record<string, string>>({});
  const [sending, setSending] = React.useState<Record<string, boolean>>({});
  const [errors, setErrors] = React.useState<Record<string, string>>({});
  // Follow-up cadence state per candidate, loaded lazily as rows render.
  const [enrollments, setEnrollments] = React.useState<
    Record<string, OutreachEnrollment | null>
  >({});
  // Which candidates have the "paste their reply" box open.
  const [replyOpen, setReplyOpen] = React.useState<Record<string, boolean>>({});
  const [replyText, setReplyText] = React.useState<Record<string, string>>({});
  const [replyBusy, setReplyBusy] = React.useState<Record<string, boolean>>({});
  const [replyResult, setReplyResult] = React.useState<
    Record<string, OutreachReplyResult>
  >({});
  // Whether the browser extension is installed & talking to us. Checked on
  // mount (the extension announces itself shortly after the page loads).
  const [extReady, setExtReady] = React.useState(false);
  React.useEffect(() => {
    const check = () => setExtReady(isExtensionReady());
    check();
    const t = setInterval(check, 1000);
    const stop = setTimeout(() => clearInterval(t), 5000);
    return () => {
      clearInterval(t);
      clearTimeout(stop);
    };
  }, []);
  const q = search.trim().toLowerCase();

  const pool = candidates
    .filter((c) => c.stage === "OUTREACH")
    .filter(
      (c) =>
        !q ||
        c.full_name.toLowerCase().includes(q) ||
        c.headline.toLowerCase().includes(q) ||
        (c.current_company ?? "").toLowerCase().includes(q),
    )
    .sort((a, b) => {
      const order = (s: OutreachStatus) => OUTREACH_STATUSES.indexOf(s);
      return order(a.outreach_status) - order(b.outreach_status);
    });

  const readyToMessage = pool.filter((c) => c.outreach_status === "NOT_CONTACTED");

  // Load (or refresh) the follow-up cadence state for one candidate.
  const loadEnrollment = React.useCallback(
    async (candidateId: string) => {
      try {
        const enr = await fetchEnrollment(job.id, candidateId);
        setEnrollments((prev) => ({ ...prev, [candidateId]: enr }));
      } catch {
        // Non-fatal — the row just won't show a follow-up chip.
      }
    },
    [job.id],
  );

  // Load cadence state once for anyone already contacted, so the follow-up chip
  // and reply box show without waiting for a fresh send.
  React.useEffect(() => {
    for (const c of pool) {
      if (c.outreach_status !== "NOT_CONTACTED" && enrollments[c.id] === undefined) {
        void loadEnrollment(c.id);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pool.map((c) => c.id).join(","), loadEnrollment]);

  const draft = async (candidate: JobCandidate) => {
    setDrafting((prev) => ({ ...prev, [candidate.id]: true }));
    try {
      const result = await draftOutreachMessage(job.id, candidate.id);
      setMessages((prev) => ({ ...prev, [candidate.id]: result.message }));
      onPatch(candidate.id, { outreach_message: result.message, outreach_channel: "LINKEDIN" });
    } finally {
      setDrafting((prev) => ({ ...prev, [candidate.id]: false }));
    }
  };

  // Real send. EMAIL goes out automatically through Resend; LINKEDIN records the
  // user's "I sent it" confirmation (no platform lets a tool send it). Either way
  // the backend advances the funnel and writes a timeline event, so we only need
  // to reflect the new status locally on success.
  const send = async (candidate: JobCandidate, channel: "EMAIL" | "LINKEDIN") => {
    const body = (messages[candidate.id] ?? candidate.outreach_message ?? "").trim();
    if (!body) {
      setErrors((prev) => ({ ...prev, [candidate.id]: "Draft a message first." }));
      return;
    }
    setSending((prev) => ({ ...prev, [candidate.id]: true }));
    setErrors((prev) => ({ ...prev, [candidate.id]: "" }));
    try {
      const event = await sendOutreach(job.id, candidate.id, { channel, body });
      if (event.status === "FAILED") {
        setErrors((prev) => ({
          ...prev,
          [candidate.id]: event.error ?? "Send failed.",
        }));
        return;
      }
      onPatch(candidate.id, {
        outreach_status:
          candidate.outreach_status === "NOT_CONTACTED"
            ? "CONTACTED"
            : candidate.outreach_status,
        outreach_channel: channel,
      });
      void loadEnrollment(candidate.id);
    } catch (err) {
      setErrors((prev) => ({
        ...prev,
        [candidate.id]: err instanceof Error ? err.message : "Send failed.",
      }));
    } finally {
      setSending((prev) => ({ ...prev, [candidate.id]: false }));
    }
  };

  // Extension flow: hand the profile URL + AI draft to the browser extension,
  // which opens LinkedIn and pre-fills the message. The USER presses Send there;
  // the extension then records the send against the backend on its own, so we
  // don't optimistically advance the status here — the funnel updates when the
  // outreach list next refreshes.
  const messageViaExtension = async (candidate: JobCandidate) => {
    const body = (messages[candidate.id] ?? candidate.outreach_message ?? "").trim();
    if (!body) {
      setErrors((prev) => ({ ...prev, [candidate.id]: "Draft a message first." }));
      return;
    }
    if (!candidate.linkedin_url) {
      setErrors((prev) => ({ ...prev, [candidate.id]: "No LinkedIn URL for this candidate." }));
      return;
    }
    setErrors((prev) => ({ ...prev, [candidate.id]: "" }));
    try {
      const result = await openLinkedInDraft({
        jobId: job.id,
        candidateId: candidate.id,
        candidateName: candidate.full_name,
        profileUrl: candidate.linkedin_url,
        message: body,
      });
      if (!result.ok) {
        setErrors((prev) => ({
          ...prev,
          [candidate.id]: result.error ?? "Extension couldn't open LinkedIn.",
        }));
      }
    } catch (err) {
      setErrors((prev) => ({
        ...prev,
        [candidate.id]: err instanceof Error ? err.message : "Extension not available.",
      }));
    }
  };

  // Paste-the-reply box (3.3): send the text to the AI, which classifies it,
  // extracts facts, drafts a response, and stops the follow-up cadence. The
  // returned status is reflected on the funnel locally.
  const submitReply = async (candidate: JobCandidate) => {
    const text = (replyText[candidate.id] ?? "").trim();
    if (!text) return;
    setReplyBusy((prev) => ({ ...prev, [candidate.id]: true }));
    setErrors((prev) => ({ ...prev, [candidate.id]: "" }));
    try {
      const result = await captureReply(job.id, candidate.id, { text });
      setReplyResult((prev) => ({ ...prev, [candidate.id]: result }));
      onPatch(candidate.id, {
        outreach_status: result.status as OutreachStatus,
      });
      void loadEnrollment(candidate.id);
    } catch (err) {
      setErrors((prev) => ({
        ...prev,
        [candidate.id]: err instanceof Error ? err.message : "Could not read reply.",
      }));
    } finally {
      setReplyBusy((prev) => ({ ...prev, [candidate.id]: false }));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-ink">
            Outreach
          </h2>
          <p className="mt-0.5 text-xs text-ink-soft">
            LinkedIn-first, since most contacts won&apos;t have a verified email. Open the
            profile, draft a message, and track who you&apos;ve contacted.
          </p>
        </div>
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter outreach…"
            className="h-9 w-52 rounded-md border border-line bg-surface pl-8 pr-3 text-xs text-ink placeholder:text-muted focus:border-accent-light focus:outline-none focus:ring-2 focus:ring-accent-light/30 dark:border-line dark:bg-surface dark:text-muted"
          />
        </div>
      </div>

      {readyToMessage.length > 0 && (
        <div className="flex items-center gap-2 rounded-md border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-700 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-300">
          <Send className="h-3.5 w-3.5 shrink-0" />
          <span>
            <span className="font-medium">{readyToMessage.length}</span> candidate
            {readyToMessage.length === 1 ? "" : "s"} ready to message —{" "}
            {extReady
              ? "click Message on LinkedIn to open their profile with the draft ready."
              : "open their profile on LinkedIn and reach out."}
          </span>
        </div>
      )}

      {extReady && (
        <div className="flex items-center gap-2 rounded-md border border-accent-4 bg-accent-soft px-3 py-2 text-xs text-accent">
          <Linkedin className="h-3.5 w-3.5 shrink-0" />
          <span>
            Extension connected — messages open pre-filled on LinkedIn. You press
            Send; SynergyScout records it automatically. It never sends for you.
          </span>
        </div>
      )}

      {pool.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-line py-16 text-center dark:border-line">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-canvas">
            <SearchX className="h-6 w-6 text-muted" />
          </div>
          <div>
            <p className="text-sm font-medium text-ink">
              No candidates in outreach yet
            </p>
            <p className="mt-0.5 text-xs text-muted">
              Move screened candidates here to start reaching out.
            </p>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {pool.map((candidate) => {
            const meta = OUTREACH_STATUS_META[candidate.outreach_status];
            const isDrafting = drafting[candidate.id];
            const isSending = sending[candidate.id];
            const message = messages[candidate.id] ?? candidate.outreach_message ?? "";
            const contacted = candidate.outreach_status !== "NOT_CONTACTED";
            const isReplyOpen = replyOpen[candidate.id];
            const reply = replyResult[candidate.id];
            return (
              <div
                key={candidate.id}
                className="rounded-lg border border-line bg-surface p-4 shadow-card dark:border-line dark:bg-surface"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <Avatar className="h-9 w-9">
                      <AvatarFallback>{initials(candidate.full_name)}</AvatarFallback>
                    </Avatar>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-sm font-medium text-ink">
                          {candidate.full_name}
                        </span>
                        <span className={cn("rounded border px-1.5 py-px text-[10px] font-medium", meta.chip)}>
                          {meta.label}
                        </span>
                        <CadenceChip enrollment={enrollments[candidate.id] ?? null} />
                      </div>
                      <p className="truncate text-xs text-ink-soft">
                        {candidate.headline}
                        {candidate.current_company ? ` · ${candidate.current_company}` : ""}
                      </p>
                    </div>
                  </div>
                  <select
                    value={candidate.outreach_status}
                    onChange={(e) =>
                      onPatch(candidate.id, {
                        outreach_status: e.target.value as OutreachStatus,
                        outreach_channel:
                          e.target.value === "NOT_CONTACTED"
                            ? null
                            : (candidate.outreach_channel ?? (candidate.linkedin_url ? "LINKEDIN" : "EMAIL")),
                      })
                    }
                    className="h-8 rounded-md border border-line bg-surface px-2 text-xs text-ink-soft focus:border-accent-light focus:outline-none dark:border-line dark:bg-surface dark:text-muted"
                  >
                    {OUTREACH_STATUSES.map((status) => (
                      <option key={status} value={status}>
                        {OUTREACH_STATUS_META[status].label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="mt-3">
                  <ChannelRow candidate={candidate} />
                </div>

                <div className="mt-3">
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => draft(candidate)}
                      disabled={isDrafting}
                    >
                      {isDrafting ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <MessageSquarePlus className="h-3.5 w-3.5" />
                      )}
                      {message ? "Redraft message" : "Draft message"}
                    </Button>
                    {!message && (
                      <span className="text-[11px] text-muted">
                        AI drafts a LinkedIn intro tailored to this candidate.
                      </span>
                    )}
                  </div>
                  {message && (
                    <textarea
                      value={message}
                      onChange={(e) => setMessages((prev) => ({ ...prev, [candidate.id]: e.target.value }))}
                      onBlur={() => onPatch(candidate.id, { outreach_message: message })}
                      rows={3}
                      className="mt-2 w-full resize-none rounded-md border border-line bg-canvas px-3 py-2 text-xs leading-relaxed text-ink-soft focus:border-accent-light focus:bg-surface focus:outline-none dark:border-line dark:bg-surface dark:text-muted"
                    />
                  )}
                </div>

                <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] text-muted">
                    Fit {candidate.fit_score} · {candidate.location ?? "location n/a"}
                  </span>
                  <div className="flex items-center gap-2">
                    {candidate.has_email && (
                      <Button
                        size="sm"
                        onClick={() => send(candidate, "EMAIL")}
                        disabled={isSending}
                        title="Send this email automatically through Resend"
                      >
                        {isSending ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Mail className="h-3.5 w-3.5" />
                        )}
                        Send email
                      </Button>
                    )}
                    <Button
                      size="sm"
                      variant={candidate.has_email ? "outline" : "primary"}
                      onClick={() =>
                        candidate.linkedin_url
                          ? messageViaExtension(candidate)
                          : send(candidate, "LINKEDIN")
                      }
                      disabled={isSending}
                      title={
                        candidate.linkedin_url
                          ? "Opens LinkedIn and pre-fills the message — you press Send, then it's recorded automatically"
                          : "You send this on LinkedIn by hand — this records that you did"
                      }
                    >
                      {isSending ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Linkedin className="h-3.5 w-3.5" />
                      )}
                      {candidate.linkedin_url
                        ? "Message on LinkedIn"
                        : "I sent it on LinkedIn"}
                    </Button>
                  </div>
                </div>
                {errors[candidate.id] && (
                  <p className="mt-2 text-[11px] text-red-600 dark:text-red-400">
                    {errors[candidate.id]}
                  </p>
                )}

                {contacted && (
                  <div className="mt-3 border-t border-line pt-3 dark:border-line">
                    {!isReplyOpen && !reply ? (
                      <button
                        type="button"
                        onClick={() =>
                          setReplyOpen((prev) => ({ ...prev, [candidate.id]: true }))
                        }
                        className="inline-flex items-center gap-1.5 text-[11px] font-medium text-ink-soft hover:text-ink-soft dark:text-muted dark:hover:text-muted"
                      >
                        <MessageSquarePlus className="h-3.5 w-3.5" />
                        They replied? Paste it here
                      </button>
                    ) : (
                      <div className="space-y-2">
                        <label className="text-[11px] font-medium text-ink-soft">
                          Paste their reply — the AI reads it, pulls out notice period,
                          salary, and contact details, and drafts your response.
                        </label>
                        <textarea
                          value={replyText[candidate.id] ?? ""}
                          onChange={(e) =>
                            setReplyText((prev) => ({ ...prev, [candidate.id]: e.target.value }))
                          }
                          rows={3}
                          placeholder="e.g. Thanks for reaching out! I'm interested. I'm on a 2-month notice…"
                          className="w-full resize-none rounded-md border border-line bg-canvas px-3 py-2 text-xs leading-relaxed text-ink-soft focus:border-accent-light focus:bg-surface focus:outline-none dark:border-line dark:bg-surface dark:text-muted"
                        />
                        <div className="flex items-center gap-2">
                          <Button
                            size="sm"
                            onClick={() => submitReply(candidate)}
                            disabled={replyBusy[candidate.id]}
                          >
                            {replyBusy[candidate.id] ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <MessageSquarePlus className="h-3.5 w-3.5" />
                            )}
                            Read reply
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() =>
                              setReplyOpen((prev) => ({ ...prev, [candidate.id]: false }))
                            }
                          >
                            Cancel
                          </Button>
                        </div>
                      </div>
                    )}

                    {reply && (
                      <div className="mt-3 space-y-2 rounded-md border border-line bg-canvas p-3 dark:border-line dark:bg-surface/50">
                        <div className="flex flex-wrap gap-2 text-[11px]">
                          <span className={cn(
                            "rounded border px-1.5 py-px font-medium",
                            reply.declined
                              ? "border-red-200 bg-red-50 text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300"
                              : "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300",
                          )}>
                            {reply.status}
                          </span>
                          {reply.notice_period && (
                            <span className="rounded border border-line px-1.5 py-px text-ink-soft dark:border-line dark:text-muted">
                              Notice: {reply.notice_period}
                            </span>
                          )}
                          {reply.salary_expectation && (
                            <span className="rounded border border-line px-1.5 py-px text-ink-soft dark:border-line dark:text-muted">
                              Salary: {reply.salary_expectation}
                            </span>
                          )}
                          {reply.email && (
                            <span className="rounded border border-line px-1.5 py-px text-ink-soft dark:border-line dark:text-muted">
                              {reply.email}
                            </span>
                          )}
                          {reply.phone && (
                            <span className="rounded border border-line px-1.5 py-px text-ink-soft dark:border-line dark:text-muted">
                              {reply.phone}
                            </span>
                          )}
                        </div>
                        {reply.summary && (
                          <p className="text-[11px] text-ink-soft">
                            {reply.summary}
                          </p>
                        )}
                        {reply.suggested_reply && (
                          <div>
                            <p className="mb-1 text-[11px] font-medium text-ink-soft">
                              Suggested reply
                            </p>
                            <p className="whitespace-pre-wrap rounded-md border border-line bg-surface px-3 py-2 text-xs leading-relaxed text-ink-soft dark:border-line dark:bg-surface dark:text-muted">
                              {reply.suggested_reply}
                            </p>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
