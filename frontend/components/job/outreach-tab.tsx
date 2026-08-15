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
import { draftOutreachMessage, sendOutreach } from "@/lib/api";
import { OUTREACH_STATUS_META, OUTREACH_STATUSES, type OutreachStatus } from "@/lib/types";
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
      <span key="li" className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 px-2 py-1 text-xs text-slate-400 dark:border-slate-700">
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
      <span key="ph" className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 px-2 py-1 text-xs text-slate-600 dark:border-slate-700 dark:text-slate-300">
        <Phone className="h-3.5 w-3.5" />
        Phone
      </span>,
    );
  }
  return <div className="flex flex-wrap items-center gap-1.5">{items}</div>;
}

export function OutreachTab({ job, candidates, onPatch }: JobTabProps) {
  const [search, setSearch] = React.useState("");
  const [drafting, setDrafting] = React.useState<Record<string, boolean>>({});
  const [messages, setMessages] = React.useState<Record<string, string>>({});
  const [sending, setSending] = React.useState<Record<string, boolean>>({});
  const [errors, setErrors] = React.useState<Record<string, string>>({});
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
    } catch (err) {
      setErrors((prev) => ({
        ...prev,
        [candidate.id]: err instanceof Error ? err.message : "Send failed.",
      }));
    } finally {
      setSending((prev) => ({ ...prev, [candidate.id]: false }));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Outreach
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            LinkedIn-first, since most contacts won&apos;t have a verified email. Open the
            profile, draft a message, and track who you&apos;ve contacted.
          </p>
        </div>
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter outreach…"
            className="h-9 w-52 rounded-md border border-slate-200 bg-white pl-8 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:border-brand-light focus:outline-none focus:ring-2 focus:ring-brand-light/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          />
        </div>
      </div>

      {readyToMessage.length > 0 && (
        <div className="flex items-center gap-2 rounded-md border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-700 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-300">
          <Send className="h-3.5 w-3.5 shrink-0" />
          <span>
            <span className="font-medium">{readyToMessage.length}</span> candidate
            {readyToMessage.length === 1 ? "" : "s"} ready to message — open their
            profile on LinkedIn and reach out.
          </span>
        </div>
      )}

      {pool.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-slate-300 py-16 text-center dark:border-slate-700">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 dark:bg-slate-800">
            <SearchX className="h-6 w-6 text-slate-400" />
          </div>
          <div>
            <p className="text-sm font-medium text-slate-700 dark:text-slate-200">
              No candidates in outreach yet
            </p>
            <p className="mt-0.5 text-xs text-slate-400">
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
            return (
              <div
                key={candidate.id}
                className="rounded-lg border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <Avatar className="h-9 w-9">
                      <AvatarFallback>{initials(candidate.full_name)}</AvatarFallback>
                    </Avatar>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                          {candidate.full_name}
                        </span>
                        <span className={cn("rounded border px-1.5 py-px text-[10px] font-medium", meta.chip)}>
                          {meta.label}
                        </span>
                      </div>
                      <p className="truncate text-xs text-slate-500 dark:text-slate-400">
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
                    className="h-8 rounded-md border border-slate-200 bg-white px-2 text-xs text-slate-700 focus:border-brand-light focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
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
                      <span className="text-[11px] text-slate-400">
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
                      className="mt-2 w-full resize-none rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs leading-relaxed text-slate-700 focus:border-brand-light focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                    />
                  )}
                </div>

                <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] text-slate-400">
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
                      onClick={() => send(candidate, "LINKEDIN")}
                      disabled={isSending}
                      title="You send this on LinkedIn by hand — this records that you did"
                    >
                      {isSending ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Linkedin className="h-3.5 w-3.5" />
                      )}
                      I sent it on LinkedIn
                    </Button>
                  </div>
                </div>
                {errors[candidate.id] && (
                  <p className="mt-2 text-[11px] text-red-600 dark:text-red-400">
                    {errors[candidate.id]}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
