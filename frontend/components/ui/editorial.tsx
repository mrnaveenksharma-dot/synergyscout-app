"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

/* ----------------------------- avatar ----------------------------- */
// Warm editorial avatars — a stable color is derived from the person's name so
// the same candidate always gets the same tone across the app.

export const AVATAR_COLORS: Record<string, string> = {
  clay: "bg-[#f4e2d4] text-[#9a4b2a]",
  sage: "bg-[#dfe9e1] text-[#2a5a4b]",
  slate: "bg-[#e0e5ec] text-[#3e5370]",
  mauve: "bg-[#eae1ec] text-[#6e4a7b]",
  sand: "bg-[#efe8d4] text-[#8a6a2c]",
  teal: "bg-[#daebe8] text-[#24635b]",
  rose: "bg-[#f2dfe3] text-[#94425b]",
  ochre: "bg-[#f0e3cd] text-[#8a5a24]",
};

const COLOR_KEYS = Object.keys(AVATAR_COLORS);

/** Pick a deterministic avatar tone from a seed string (usually a name). */
export function avatarColor(seed: string): string {
  let hash = 0;
  for (let i = 0; i < seed.length; i++) {
    hash = (hash * 31 + seed.charCodeAt(i)) >>> 0;
  }
  return COLOR_KEYS[hash % COLOR_KEYS.length];
}

const AVATAR_SIZES = {
  xs: "h-6 w-6 text-[9px]",
  sm: "h-8 w-8 text-[11px]",
  md: "h-10 w-10 text-xs",
  lg: "h-12 w-12 text-sm",
  xl: "h-16 w-16 text-lg",
} as const;

export function Avatar({
  initials,
  color,
  size = "md",
  ring = false,
  className,
}: {
  initials: string;
  color: string;
  size?: keyof typeof AVATAR_SIZES;
  ring?: boolean;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex shrink-0 select-none items-center justify-center rounded-full font-semibold tracking-wide",
        AVATAR_COLORS[color] ?? AVATAR_COLORS.sage,
        AVATAR_SIZES[size],
        ring && "ring-2 ring-surface",
        className,
      )}
    >
      {initials}
    </div>
  );
}

export function AvatarStack({
  people,
  max = 3,
  size = "xs",
}: {
  people: { initials: string; color: string }[];
  max?: number;
  size?: "xs" | "sm";
}) {
  const shown = people.slice(0, max);
  const extra = people.length - shown.length;
  return (
    <div className="flex items-center -space-x-1.5">
      {shown.map((p, i) => (
        <Avatar key={i} initials={p.initials} color={p.color} size={size} ring />
      ))}
      {extra > 0 && (
        <div
          className={cn(
            "flex items-center justify-center rounded-full bg-canvas font-semibold text-ink-3 ring-2 ring-surface",
            size === "xs" ? "h-6 w-6 text-[9px]" : "h-8 w-8 text-[11px]",
          )}
        >
          +{extra}
        </div>
      )}
    </div>
  );
}

/* ------------------------------ pill ------------------------------ */

export function Pill({
  children,
  tone = "neutral",
  className,
}: {
  children: React.ReactNode;
  tone?: "neutral" | "accent" | "amber" | "sky" | "rose";
  className?: string;
}) {
  const tones = {
    neutral: "bg-canvas text-ink-2 hover:bg-line-2",
    accent: "bg-accent-3 text-accent hover:bg-accent-4",
    amber: "bg-amber-50 text-amber-700 hover:bg-amber-100",
    sky: "bg-sky-50 text-sky-700 hover:bg-sky-100",
    rose: "bg-rose-50 text-rose-700 hover:bg-rose-100",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors duration-150",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

/* ----------------------------- kicker ----------------------------- */

export function Kicker({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <p className={cn("font-serif text-[13px] italic text-ink-3", className)}>
      {children}
    </p>
  );
}

/* --------------------------- icon button -------------------------- */

export function IconBtn({
  children,
  title,
  onClick,
  active,
  className,
}: {
  children: React.ReactNode;
  title?: string;
  onClick?: () => void;
  active?: boolean;
  className?: string;
}) {
  return (
    <button
      type="button"
      title={title}
      onClick={onClick}
      className={cn(
        "flex h-8 w-8 items-center justify-center rounded-lg text-ink-3 transition-colors duration-150 hover:bg-canvas hover:text-ink",
        active && "bg-accent-3 text-accent hover:bg-accent-3 hover:text-accent",
        className,
      )}
    >
      {children}
    </button>
  );
}

/* ---------------------------- chip filter ------------------------- */

export function Chip({
  active,
  onClick,
  children,
  count,
}: {
  active?: boolean;
  onClick?: () => void;
  children: React.ReactNode;
  count?: number;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[12px] font-medium transition-all duration-150",
        active
          ? "border-accent bg-accent text-white shadow-sm hover:bg-accent-2"
          : "border-line bg-surface text-ink-2 hover:border-ink-4/70 hover:bg-canvas hover:text-ink",
      )}
    >
      {children}
      {count !== undefined && (
        <span
          className={cn(
            "rounded-full px-1.5 text-[10.5px] leading-4",
            active ? "bg-white/20" : "bg-canvas text-ink-3",
          )}
        >
          {count}
        </span>
      )}
    </button>
  );
}
