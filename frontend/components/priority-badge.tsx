"use client";

import { Zap } from "lucide-react";
import { cn } from "@/lib/utils";
import type { OutreachPriority } from "@/lib/types";

// Colour for each outreach tier. Warm evergreen for the strongest, cooling to
// muted grey for a long shot — reads at a glance next to a fit chip.
export const PRIORITY_TONE: Record<OutreachPriority["tier"], string> = {
  reach_now: "border-accent-4 bg-accent-3 text-accent",
  good_time: "border-amber-200 bg-amber-50 text-amber-700",
  warm: "border-line bg-canvas text-ink-2",
  long_shot: "border-line bg-canvas text-ink-4",
};

// The "who to reach out to next" badge: a 0-100 score + plain-language tier,
// with the driving signals on hover. Renders nothing for candidates profiled
// before scoring existed. ``compact`` drops the tier label to just the number,
// for tight table cells.
export function PriorityBadge({
  priority,
  compact = false,
}: {
  priority: OutreachPriority | null | undefined;
  compact?: boolean;
}) {
  if (!priority) return null;
  return (
    <span
      title={
        priority.signals.length
          ? `${priority.tier_label} — ${priority.signals.join(" · ")}`
          : priority.reason
      }
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10.5px] font-semibold tabular-nums",
        PRIORITY_TONE[priority.tier],
      )}
    >
      <Zap className="h-3 w-3 shrink-0" />
      {compact ? priority.score : `${priority.score} · ${priority.tier_label}`}
    </span>
  );
}
