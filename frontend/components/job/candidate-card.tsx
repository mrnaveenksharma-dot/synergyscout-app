"use client";

import * as React from "react";
import {
  ArrowRight,
  ExternalLink,
  Linkedin,
  Mail,
  Phone,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { PIPELINE_STAGE_META } from "@/lib/types";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { initials } from "@/lib/utils";
import type { JobCandidate } from "@/lib/types";

interface JobCandidateCardProps {
  candidate: JobCandidate;
  actionLabel?: string;
  onAction?: (candidate: JobCandidate) => void;
  onOpen?: (candidate: JobCandidate) => void;
}

function channelChips(c: JobCandidate) {
  const chips: React.ReactNode[] = [];
  if (c.source_channel === "INTERNAL_POOL") {
    chips.push(
      <span
        key="pool"
        title="Recycled from your talent pool — found on an earlier run, no new search cost"
        className="inline-flex items-center gap-1 rounded border border-violet-200 bg-violet-50 px-1 py-px text-[10px] font-medium text-violet-700 dark:border-violet-500/30 dark:bg-violet-500/10 dark:text-violet-400"
      >
        <RefreshCw className="h-2.5 w-2.5" /> From pool
      </span>,
    );
  }
  if (c.linkedin_url) {
    chips.push(
      <span
        key="li"
        className="inline-flex items-center gap-1 rounded border border-blue-200 bg-blue-50 px-1 py-px text-[10px] font-medium text-blue-700 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-400"
      >
        <Linkedin className="h-2.5 w-2.5" /> LinkedIn
      </span>,
    );
  }
  if (c.has_verified_email) {
    chips.push(
      <span
        key="email"
        className="inline-flex items-center gap-1 rounded border border-emerald-200 bg-emerald-50 px-1 py-px text-[10px] font-medium text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400"
      >
        <ShieldCheck className="h-2.5 w-2.5" /> Email ✓
      </span>,
    );
  } else if (c.has_email) {
    chips.push(
      <span
        key="email"
        className="inline-flex items-center gap-1 rounded border border-amber-200 bg-amber-50 px-1 py-px text-[10px] font-medium text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-400"
      >
        <Mail className="h-2.5 w-2.5" /> Email unverified
      </span>,
    );
  }
  if (c.has_phone) {
    chips.push(
      <span
        key="phone"
        className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-1 py-px text-[10px] font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
      >
        <Phone className="h-2.5 w-2.5" /> Phone
      </span>,
    );
  }
  return chips;
}

export function JobCandidateCard({
  candidate,
  actionLabel,
  onAction,
  onOpen,
}: JobCandidateCardProps) {
  const meta = PIPELINE_STAGE_META[candidate.stage];
  return (
    <div className="flex flex-col gap-3 rounded-lg border border-slate-200 bg-white p-3.5 shadow-card transition-shadow hover:shadow-md dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-3">
          <Avatar className="h-9 w-9">
            <AvatarFallback>{initials(candidate.full_name)}</AvatarFallback>
          </Avatar>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onOpen?.(candidate)}
                className="truncate text-sm font-medium text-slate-900 hover:text-brand dark:text-slate-100 dark:hover:text-brand-light"
              >
                {candidate.full_name}
              </button>
              {candidate.linkedin_url && (
                <a
                  href={candidate.linkedin_url}
                  target="_blank"
                  rel="noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="text-slate-400 hover:text-blue-600 dark:hover:text-blue-400"
                >
                  <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
            <p className="truncate text-xs text-slate-500 dark:text-slate-400">
              {candidate.headline}
              {candidate.current_company ? ` · ${candidate.current_company}` : ""}
            </p>
          </div>
        </div>
        <span
          className={cn(
            "shrink-0 rounded border px-1.5 py-px text-[10px] font-semibold tabular-nums",
            candidate.fit_score >= 80
              ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400"
              : candidate.fit_score >= 60
                ? "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-400"
                : "border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400",
          )}
        >
          {candidate.fit_score}
        </span>
      </div>

      {candidate.ai_summary && (
        <p className="line-clamp-2 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
          {candidate.ai_summary}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-1">
        <span
          className={cn(
            "inline-flex items-center gap-1 rounded border px-1 py-px text-[10px] font-medium",
            meta.chip,
          )}
        >
          <span className={cn("h-1.5 w-1.5 rounded-full", meta.dot)} />
          {meta.label}
        </span>
        {channelChips(candidate)}
      </div>

      {actionLabel && onAction && (
        <div className="mt-auto">
          <Button
            size="sm"
            variant="outline"
            className="w-full"
            onClick={() => onAction(candidate)}
          >
            <ArrowRight className="h-3.5 w-3.5" />
            {actionLabel}
          </Button>
        </div>
      )}
    </div>
  );
}
