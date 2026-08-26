"use client";

// "Sync replies" — the user-initiated, review-before-apply reply importer.
//
// Ban-safety: this NEVER runs on its own. The user opens their LinkedIn
// messages tab, clicks "Sync replies", and the extension reads only the threads
// already rendered on screen (no scrolling, no polling). We then match sender
// names to candidates the user is awaiting a reply from, show the matches for
// review, and only write the ones the user confirms.

import * as React from "react";
import { Loader2, RefreshCcw, X, Check, MessageSquareText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  isExtensionReady,
  readLinkedInInbox,
  syncReplies,
  type InboxThread,
  type SyncReplyItem,
} from "@/lib/extension-bridge";
import type { QueueReply, QueueFollowup } from "@/lib/types";

// One candidate we might have a reply for: enough to match a name and post to
// the per-job /reply endpoint.
interface Candidate {
  jobId: string;
  candidateId: string;
  name: string;
}

// A thread the extension read, paired with the candidate we think it's from.
interface Match {
  candidate: Candidate;
  thread: InboxThread;
  text: string; // editable reply text (defaults to the on-screen snippet)
  apply: boolean;
}

function normalize(name: string): string {
  return name.toLowerCase().replace(/\s+/g, " ").trim();
}

// Match an inbox sender name to a candidate. LinkedIn sometimes decorates the
// name (status dots, "· 3rd"), so we compare on the leading words.
function matchCandidate(
  threadName: string,
  candidates: Candidate[],
): Candidate | null {
  const t = normalize(threadName);
  if (!t) return null;
  let best: Candidate | null = null;
  for (const c of candidates) {
    const n = normalize(c.name);
    if (!n) continue;
    if (t === n || t.startsWith(n) || n.startsWith(t)) {
      best = c;
      break;
    }
  }
  return best;
}

export function SyncRepliesButton({
  replies,
  followups,
  onApplied,
}: {
  replies: QueueReply[];
  followups: QueueFollowup[];
  onApplied: () => void;
}) {
  const [extReady, setExtReady] = React.useState(false);
  const [reading, setReading] = React.useState(false);
  const [applying, setApplying] = React.useState(false);
  const [error, setError] = React.useState("");
  const [matches, setMatches] = React.useState<Match[] | null>(null);
  const [unmatched, setUnmatched] = React.useState<InboxThread[]>([]);
  const [done, setDone] = React.useState<string>("");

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

  // People we're plausibly awaiting a reply from: everyone the queue knows about
  // (follow-ups due + replies already flagged). De-duped by candidate+job.
  const candidates = React.useMemo<Candidate[]>(() => {
    const seen = new Set<string>();
    const out: Candidate[] = [];
    for (const f of followups) {
      const key = f.job_id + f.candidate_id;
      if (seen.has(key)) continue;
      seen.add(key);
      out.push({ jobId: f.job_id, candidateId: f.candidate_id, name: f.candidate_name });
    }
    for (const r of replies) {
      const key = r.job_id + r.candidate_id;
      if (seen.has(key)) continue;
      seen.add(key);
      out.push({ jobId: r.job_id, candidateId: r.candidate_id, name: r.candidate_name });
    }
    return out;
  }, [followups, replies]);

  const startSync = async () => {
    setError("");
    setDone("");
    setReading(true);
    try {
      const res = await readLinkedInInbox();
      if (!res.ok) {
        setError(res.error ?? "Couldn't read your LinkedIn inbox.");
        return;
      }
      const threads = res.threads ?? [];
      if (threads.length === 0) {
        setError("No message threads are on screen. Open LinkedIn messages, then sync.");
        return;
      }
      const matched: Match[] = [];
      const missed: InboxThread[] = [];
      for (const thread of threads) {
        const candidate = matchCandidate(thread.name, candidates);
        if (candidate) {
          matched.push({ candidate, thread, text: thread.snippet, apply: true });
        } else {
          missed.push(thread);
        }
      }
      setMatches(matched);
      setUnmatched(missed);
      if (matched.length === 0) {
        setError(
          "Read your inbox, but none of the visible senders match a candidate you're awaiting a reply from.",
        );
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "The extension didn't respond — is it installed and is LinkedIn open?",
      );
    } finally {
      setReading(false);
    }
  };

  const applySelected = async () => {
    if (!matches) return;
    const chosen = matches.filter((m) => m.apply && m.text.trim());
    if (chosen.length === 0) {
      setError("Nothing selected to import.");
      return;
    }
    setApplying(true);
    setError("");
    try {
      const items: SyncReplyItem[] = chosen.map((m) => ({
        jobId: m.candidate.jobId,
        candidateId: m.candidate.candidateId,
        text: m.text.trim(),
      }));
      const res = await syncReplies(items);
      if (!res.ok) {
        setError("The backend rejected the sync. Nothing was changed.");
        return;
      }
      setDone(`Imported ${chosen.length} repl${chosen.length === 1 ? "y" : "ies"}.`);
      setMatches(null);
      setUnmatched([]);
      onApplied();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't import replies.");
    } finally {
      setApplying(false);
    }
  };

  const close = () => {
    setMatches(null);
    setUnmatched([]);
    setError("");
  };

  const toggle = (i: number) =>
    setMatches((prev) =>
      prev ? prev.map((m, j) => (j === i ? { ...m, apply: !m.apply } : m)) : prev,
    );

  const edit = (i: number, text: string) =>
    setMatches((prev) =>
      prev ? prev.map((m, j) => (j === i ? { ...m, text } : m)) : prev,
    );

  return (
    <>
      <div className="flex flex-col items-end gap-1">
        <Button variant="outline" onClick={startSync} disabled={reading || !extReady}>
          {reading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <RefreshCcw className="h-4 w-4" />
          )}
          Sync replies
        </Button>
        {!extReady && (
          <span className="text-[11px] text-ink-soft">
            Install the extension &amp; open LinkedIn to sync
          </span>
        )}
        {done && <span className="text-[11px] text-accent">{done}</span>}
      </div>

      {error && !matches && (
        <p className="mt-2 w-full text-right text-[12px] text-amber-600">{error}</p>
      )}

      {matches && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4">
          <div className="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-xl">
            <div className="flex items-start justify-between gap-3 border-b border-line-2 px-5 py-4">
              <div>
                <h2 className="flex items-center gap-2 text-[15px] font-semibold text-ink">
                  <MessageSquareText className="h-4 w-4 text-accent" />
                  Review replies before importing
                </h2>
                <p className="mt-1 text-[12px] text-ink-3">
                  Read from your open LinkedIn inbox. Nothing is saved until you
                  click Import. Edit any text that got cut off.
                </p>
              </div>
              <button
                type="button"
                onClick={close}
                className="rounded-lg p-1.5 text-ink-3 hover:bg-canvas hover:text-ink"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-5 py-4">
              {matches.length === 0 && (
                <p className="text-[13px] text-ink-3">
                  No visible senders matched a candidate you&apos;re awaiting a reply
                  from.
                </p>
              )}
              {matches.map((m, i) => (
                <div
                  key={m.candidate.jobId + m.candidate.candidateId}
                  className={cn(
                    "rounded-xl border p-3 transition-all",
                    m.apply ? "border-accent-4 bg-accent-soft/40" : "border-line bg-canvas",
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <label className="flex items-center gap-2 text-[13px] font-semibold text-ink">
                      <input
                        type="checkbox"
                        checked={m.apply}
                        onChange={() => toggle(i)}
                        className="h-4 w-4 rounded border-line accent-[#2a5a4b]"
                      />
                      {m.candidate.name}
                    </label>
                    <span className="text-[11px] text-ink-4">
                      matched “{m.thread.name}”
                    </span>
                  </div>
                  <textarea
                    value={m.text}
                    onChange={(e) => edit(i, e.target.value)}
                    rows={2}
                    className="mt-2 w-full resize-none rounded-lg border border-line bg-surface px-2.5 py-1.5 text-[12.5px] text-ink outline-none focus:border-accent"
                  />
                </div>
              ))}

              {unmatched.length > 0 && (
                <details className="rounded-lg border border-line bg-canvas px-3 py-2 text-[12px] text-ink-3">
                  <summary className="cursor-pointer font-medium text-ink-2">
                    {unmatched.length} other visible thread
                    {unmatched.length === 1 ? "" : "s"} didn&apos;t match a candidate
                  </summary>
                  <ul className="mt-2 space-y-1">
                    {unmatched.map((u, i) => (
                      <li key={i} className="truncate">
                        {u.name}
                        {u.snippet ? ` — ${u.snippet}` : ""}
                      </li>
                    ))}
                  </ul>
                </details>
              )}

              {error && <p className="text-[12px] text-amber-600">{error}</p>}
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-line-2 px-5 py-3">
              <Button variant="outline" onClick={close} disabled={applying}>
                Cancel
              </Button>
              <Button onClick={applySelected} disabled={applying || matches.length === 0}>
                {applying ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Check className="h-4 w-4" />
                )}
                Import selected
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
