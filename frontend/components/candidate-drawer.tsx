"use client";

import * as React from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  BadgeCheck,
  BookOpen,
  Briefcase,
  Calendar,
  ExternalLink,
  Github,
  Globe,
  GraduationCap,
  Linkedin,
  Loader2,
  Mail,
  MapPin,
  MessageSquareText,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Users,
  X,
} from "lucide-react";
import { fetchCandidateDetail, patchCandidate } from "@/lib/api";
import { formatDate, initials, cn } from "@/lib/utils";
import {
  CANDIDATE_STATUS_META,
  type Contact,
  type LinkedInProfile,
  getLinkedInProfile,
} from "@/lib/types";
import { useAppStore } from "@/stores/app";
import { Avatar, AvatarFallback, AvatarImage } from "./ui/avatar";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Textarea } from "./ui/textarea";

const sourceBadge: Record<Contact["source_method"], "slate" | "purple" | "blue"> =
  {
    REGEX: "slate",
    GITHUB_COMMIT: "purple",
    HUNTER_FINDER: "blue",
    HUNTER_PATTERN: "blue",
  };

const sourceLabel: Record<Contact["source_method"], string> = {
  REGEX: "On their profile",
  GITHUB_COMMIT: "GitHub commit",
  HUNTER_FINDER: "Hunter lookup",
  HUNTER_PATTERN: "Pattern guess",
};

const statusTone: Record<string, "slate" | "emerald" | "red"> = {
  NEW: "slate",
  SHORTLISTED: "emerald",
  REJECTED: "red",
};

function formatConnections(n: number | undefined): string {
  if (!n || n <= 0) return "";
  return n.toLocaleString("en-US");
}

export function CandidateDrawer() {
  const selectedId = useAppStore((s) => s.selectedCandidateId);
  const closeCandidate = useAppStore((s) => s.closeCandidate);
  const queryClient = useQueryClient();
  const [note, setNote] = React.useState("");

  React.useEffect(() => {
    setNote("");
  }, [selectedId]);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["candidate-detail", selectedId],
    queryFn: () => fetchCandidateDetail(selectedId!),
    enabled: !!selectedId,
  });

  React.useEffect(() => {
    if (data?.shortlist_note) setNote(data.shortlist_note);
  }, [data?.shortlist_note]);

  React.useEffect(() => {
    if (!selectedId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeCandidate();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [selectedId, closeCandidate]);

  const patchMutation = useMutation({
    mutationFn: (payload: Parameters<typeof patchCandidate>[1]) =>
      patchCandidate(selectedId!, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(["candidate-detail", selectedId], updated);
      queryClient.invalidateQueries({ queryKey: ["candidates"] });
      queryClient.invalidateQueries({ queryKey: ["job-candidates"] });
    },
  });

  const open = !!selectedId;

  if (!open) return null;

  const li: LinkedInProfile | null = data ? getLinkedInProfile(data.raw_data) : null;
  const liExp = li?.experience ?? [];
  const liEdu = li?.education ?? [];
  const liSkills = li?.skills ?? [];
  const connCount = formatConnections(li?.connections);

  const handleShortlist = () =>
    patchMutation.mutate({ status: "SHORTLISTED", shortlist_note: note || undefined });

  const handleReject = () =>
    patchMutation.mutate({ status: "REJECTED", shortlist_note: note || undefined });

  return (
    <div className="fixed inset-0 z-40" role="dialog" aria-modal="true">
      <div
        className="animate-fade-in absolute inset-0 bg-slate-950/40 backdrop-blur-[2px]"
        onClick={closeCandidate}
      />
      <div className="animate-drawer-in absolute right-0 top-0 flex h-full w-full max-w-2xl flex-col border-l border-slate-200 bg-white shadow-drawer dark:border-slate-800 dark:bg-slate-900">
        {isLoading || isError || !data ? (
          <div className="flex h-full items-center justify-center p-8">
            <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
              {isLoading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Loading profile…
                </>
              ) : (
                "Candidate unavailable — check the backend."
              )}
            </div>
          </div>
        ) : (
          <>
            {/* LinkedIn-style hero: banner + avatar + name + headline */}
            <div className="relative shrink-0">
              <div className="h-28 w-full bg-gradient-to-r from-[#0a66c2] via-[#0a66c2]/80 to-[#003d7a] dark:from-[#0a66c2]/80 dark:to-[#003d7a]/80" />
              <button
                type="button"
                onClick={closeCandidate}
                className="absolute right-4 top-3 rounded-md bg-black/25 p-1.5 text-white transition-colors hover:bg-black/40"
                aria-label="Close drawer"
              >
                <X className="h-4 w-4" />
              </button>

              <div className="px-6 pb-4">
                <div className="flex items-end gap-4">
                  <Avatar className="h-24 w-24 rounded-full border-4 border-white shadow-lg dark:border-slate-900">
                    <AvatarImage src={undefined} alt="" />
                    <AvatarFallback className="bg-brand text-xl font-semibold text-white">
                      {initials(data.full_name)}
                    </AvatarFallback>
                  </Avatar>
                  <div className="min-w-0 flex-1 pb-0.5">
                    <div className="flex items-center gap-2">
                      <h2 className="truncate text-xl font-semibold text-slate-900 dark:text-slate-100">
                        {data.full_name}
                      </h2>
                      <Badge tone={statusTone[data.status ?? "NEW"]} className="shrink-0">
                        {CANDIDATE_STATUS_META[data.status ?? "NEW"].label}
                      </Badge>
                    </div>
                    <p className="mt-0.5 truncate text-sm text-slate-600 dark:text-slate-300">
                      {data.headline || "—"}
                    </p>
                    {(data.location || li?.location) && (
                      <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
                        <MapPin className="h-3.5 w-3.5 shrink-0" />
                        <span className="truncate">{li?.location || data.location}</span>
                      </p>
                    )}
                    {(connCount || li?.followers) && (
                      <p className="mt-1 flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                        {connCount && (
                          <span className="inline-flex items-center gap-1">
                            <Users className="h-3.5 w-3.5" />
                            {connCount} connections
                          </span>
                        )}
                        {li?.followers ? (
                          <span className="inline-flex items-center gap-1">
                            <span className="font-medium text-slate-700 dark:text-slate-200">
                              {li.followers.toLocaleString("en-US")}
                            </span>
                            followers
                          </span>
                        ) : null}
                      </p>
                    )}
                  </div>
                </div>

                {/* Quick links */}
                <div className="mt-3 flex flex-wrap gap-2">
                  {data.linkedin_url && (
                    <a
                      href={data.linkedin_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-md bg-[#0a66c2] px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-[#004182]"
                    >
                      <Linkedin className="h-3.5 w-3.5" /> View LinkedIn profile
                      <ExternalLink className="h-3 w-3 opacity-70" />
                    </a>
                  )}
                  {data.github_url && (
                    <a
                      href={data.github_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-100 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-800"
                    >
                      <Github className="h-3.5 w-3.5" /> GitHub
                      <ExternalLink className="h-3 w-3 text-slate-400" />
                    </a>
                  )}
                  {data.portfolio_url && (
                    <a
                      href={data.portfolio_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-100 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-800"
                    >
                      <Globe className="h-3.5 w-3.5" /> Portfolio
                      <ExternalLink className="h-3 w-3 text-slate-400" />
                    </a>
                  )}
                </div>
              </div>
            </div>

            <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
              {/* AI summary */}
              <section>
                <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  <Sparkles className="h-3.5 w-3.5 text-brand dark:text-brand-light" />
                  AI Summary
                </div>
                <p className="rounded-lg border border-brand-light/20 bg-brand-light/5 px-4 py-3 text-sm leading-relaxed text-slate-700 dark:border-brand-light/30 dark:bg-brand-light/10 dark:text-slate-200">
                  {data.ai_summary || "No summary yet."}
                </p>
              </section>

              {/* Fit score + rationale */}
              <section className="flex items-start gap-4 rounded-lg border border-slate-200 px-4 py-3 dark:border-slate-800">
                <div className="flex flex-col items-center gap-1.5">
                  <div
                    className={cn(
                      "flex h-14 w-14 items-center justify-center rounded-xl border-2 font-mono text-lg font-bold tabular-nums",
                      data.fit_score >= 80
                        ? "border-emerald-500 bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400"
                        : data.fit_score >= 60
                          ? "border-amber-500 bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-400"
                          : "border-slate-300 bg-slate-50 text-slate-600 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-300",
                    )}
                  >
                    {Math.round(data.fit_score)}
                  </div>
                  <span className="text-[10px] uppercase tracking-wider text-slate-400">
                    fit score
                  </span>
                </div>
                <div className="flex-1">
                  <div className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Client-ready rationale
                  </div>
                  <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                    {data.fit_rationale || "—"}
                  </p>
                </div>
              </section>

              {/* About — LinkedIn-style */}
              {li?.about ? (
                <section>
                  <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    <Users className="h-3.5 w-3.5" />
                    About
                  </div>
                  <p className="whitespace-pre-line text-sm leading-relaxed text-slate-700 dark:text-slate-200">
                    {li.about}
                  </p>
                </section>
              ) : data.raw_bio ? (
                <section>
                  <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    <Users className="h-3.5 w-3.5" />
                    About
                  </div>
                  <p className="whitespace-pre-line text-sm leading-relaxed text-slate-700 dark:text-slate-200">
                    {data.raw_bio}
                  </p>
                </section>
              ) : null}

              {/* Experience — LinkedIn-style timeline */}
              <section>
                <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  <Briefcase className="h-3.5 w-3.5" />
                  Experience
                  {liExp.length > 0 && (
                    <span className="font-normal normal-case text-slate-400">
                      · {liExp.length} roles
                    </span>
                  )}
                </div>
                {liExp.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-slate-300 px-4 py-3 text-center text-xs text-slate-400 dark:border-slate-700">
                    No experience details extracted.
                  </p>
                ) : (
                  <div className="space-y-4">
                    {liExp.map((exp, i) => (
                      <div key={i} className="flex gap-3">
                        {/* Timeline */}
                        <div className="flex flex-col items-center">
                          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-[10px] font-bold uppercase text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                            {exp.company ? exp.company.slice(0, 2) : "—"}
                          </div>
                          {i < liExp.length - 1 && (
                            <div className="w-px flex-1 bg-slate-200 dark:bg-slate-700" />
                          )}
                        </div>
                        <div className="min-w-0 flex-1 pb-1">
                          <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                              {exp.role || "Role"}
                            </h3>
                            {exp.is_current && (
                              <span className="inline-flex items-center rounded-full bg-emerald-50 px-2 py-px text-[10px] font-medium text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400">
                                Current
                              </span>
                            )}
                          </div>
                          <p className="text-sm text-slate-600 dark:text-slate-300">
                            {exp.company || "—"}
                          </p>
                          {(exp.period || exp.location) && (
                            <p className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-slate-500 dark:text-slate-400">
                              {exp.period && (
                                <span className="inline-flex items-center gap-1">
                                  <Calendar className="h-3 w-3" /> {exp.period}
                                </span>
                              )}
                              {exp.location && (
                                <span className="inline-flex items-center gap-1">
                                  <MapPin className="h-3 w-3" /> {exp.location}
                                </span>
                              )}
                            </p>
                          )}
                          {exp.description && (
                            <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                              {exp.description}
                            </p>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Education — LinkedIn-style */}
              {liEdu.length > 0 && (
                <section>
                  <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    <GraduationCap className="h-3.5 w-3.5" />
                    Education
                  </div>
                  <div className="space-y-4">
                    {liEdu.map((edu, i) => (
                      <div key={i} className="flex gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-[10px] font-bold uppercase text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                          {edu.school ? edu.school.slice(0, 2) : "ED"}
                        </div>
                        <div className="min-w-0 flex-1">
                          <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                            {edu.school || edu.degree || "School"}
                          </h3>
                          {edu.degree && (
                            <p className="text-sm text-slate-600 dark:text-slate-300">
                              {edu.degree}
                            </p>
                          )}
                          {edu.period && (
                            <p className="mt-0.5 flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400">
                              <BookOpen className="h-3 w-3" /> {edu.period}
                            </p>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {/* Skills — LinkedIn-style tag cloud */}
              {liSkills.length > 0 && (
                <section>
                  <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    <Sparkles className="h-3.5 w-3.5" />
                    Skills & Endorsements
                    <span className="font-normal normal-case text-slate-400">
                      · {liSkills.length}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {liSkills.slice(0, 40).map((skill) => (
                      <span
                        key={skill}
                        className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                      >
                        {skill}
                      </span>
                    ))}
                    {liSkills.length > 40 && (
                      <span className="px-1 py-1 text-xs text-slate-400">
                        +{liSkills.length - 40} more
                      </span>
                    )}
                  </div>
                </section>
              )}

              {/* Verified contacts */}
              <section>
                <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Verified Contact Data
                </div>
                <div className="space-y-2">
                  {data.contacts.length === 0 && (
                    <p className="rounded-lg border border-dashed border-slate-300 px-4 py-3 text-center text-xs text-slate-400 dark:border-slate-700">
                      No contact methods discovered yet.
                    </p>
                  )}
                  {data.contacts.map((contact) => (
                    <div
                      key={contact.id}
                      className="flex items-center gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 dark:border-slate-800 dark:bg-slate-800/50"
                    >
                      <Avatar className="h-9 w-9">
                        {contact.gravatar_avatar_url ? (
                          <AvatarImage
                            src={contact.gravatar_avatar_url}
                            alt=""
                          />
                        ) : null}
                        <AvatarFallback>
                          <Mail className="h-3.5 w-3.5" />
                        </AvatarFallback>
                      </Avatar>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5">
                          <span className="truncate font-mono text-sm text-slate-800 dark:text-slate-100">
                            {contact.email}
                          </span>
                          {contact.is_verified ? (
                            <BadgeCheck className="h-4 w-4 shrink-0 text-emerald-500" />
                          ) : (
                            <span className="shrink-0 text-[10px] font-medium text-amber-500">
                              unverified
                            </span>
                          )}
                        </div>
                        <div className="mt-1 flex items-center gap-2">
                          <Badge tone={sourceBadge[contact.source_method]} className="font-mono text-[10px]">
                            {sourceLabel[contact.source_method]}
                          </Badge>
                          <span className="font-mono text-[10px] tabular-nums text-slate-400">
                            confidence {Math.round(contact.confidence_score * 100)}%
                          </span>
                        </div>
                      </div>
                      {contact.phone && (
                        <span className="hidden shrink-0 font-mono text-xs text-slate-500 sm:block dark:text-slate-400">
                          {contact.phone}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </section>

              {/* Shortlist note */}
              <section>
                <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  <MessageSquareText className="h-3.5 w-3.5" />
                  Shortlist note
                </div>
                <Textarea
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Internal note for the hiring team…"
                  className="min-h-[80px]"
                />
              </section>
            </div>

            {/* Actions */}
            <div className="flex items-center gap-2 border-t border-slate-200 px-6 py-4 dark:border-slate-800">
              <Button
                onClick={handleShortlist}
                disabled={patchMutation.isPending}
                className="flex-1 bg-emerald-600 hover:bg-emerald-700"
              >
                {patchMutation.isPending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <ThumbsUp className="h-4 w-4" />
                )}
                Shortlist
              </Button>
              <Button
                variant="destructive"
                onClick={handleReject}
                disabled={patchMutation.isPending}
                className="flex-1"
              >
                <ThumbsDown className="h-4 w-4" />
                Reject
              </Button>
              <span className="ml-1 shrink-0 text-xs text-slate-400">
                Added {formatDate(data.created_at)}
              </span>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
