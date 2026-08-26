"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  BarChart3,
  Briefcase,
  ChevronDown,
  FolderOpen,
  LayoutDashboard,
  Send,
  Settings,
  Users,
  Zap,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { fetchJobs } from "@/lib/api";
import { useSettingsStore } from "@/stores/settings";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  match: (p: string) => boolean;
}

interface NavGroup {
  label: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: "Overview",
    items: [{ href: "/", label: "Dashboard", icon: LayoutDashboard, match: (p) => p === "/" }],
  },
  {
    label: "Sourcing",
    items: [
      { href: "/jobs", label: "Jobs", icon: Briefcase, match: (p) => p.startsWith("/jobs") },
      { href: "/candidates", label: "Candidates", icon: Users, match: (p) => p.startsWith("/candidates") },
      { href: "/talent-pool", label: "Talent Pool", icon: FolderOpen, match: (p) => p.startsWith("/talent-pool") },
      { href: "/runs", label: "Sourcing Runs", icon: Zap, match: (p) => p.startsWith("/runs") },
    ],
  },
  {
    label: "Engage",
    items: [{ href: "/outreach", label: "Outreach", icon: Send, match: (p) => p.startsWith("/outreach") }],
  },
  {
    label: "Insights",
    items: [{ href: "/reports", label: "Reports", icon: BarChart3, match: (p) => p.startsWith("/reports") }],
  },
  {
    label: "System",
    items: [{ href: "/settings", label: "Settings", icon: Settings, match: (p) => p.startsWith("/settings") }],
  },
];

const ACTIVE = ["QUEUED", "PARSING", "SOURCING"];

export function Sidebar() {
  const pathname = usePathname();
  const demoMode = useSettingsStore((s) => s.demoMode);

  const { data } = useQuery({ queryKey: ["jobs"], queryFn: () => fetchJobs(50, 0) });
  const jobs = data?.items ?? [];
  const activeRuns = jobs.filter((j) => ACTIVE.includes(j.status));
  const topProgress = activeRuns.length ? Math.max(...activeRuns.map((j) => j.progress)) : 0;

  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-line bg-surface">
      {/* Brand */}
      <div className="flex h-16 shrink-0 items-center gap-2.5 px-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-[10px] bg-accent font-serif text-lg font-semibold text-white shadow-sm">
          S
        </div>
        <div className="leading-tight">
          <div className="font-serif text-[16px] font-semibold tracking-tight text-rail-ink">Synergy Scout</div>
          <div className="text-[10.5px] font-medium uppercase tracking-[0.14em] text-rail-muted">Sourcing workspace</div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-2">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-4">
              {group.label}
            </div>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const active = item.match(pathname);
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "group relative flex items-center gap-3 rounded-[10px] px-3 py-[9px] text-[13px] font-medium transition-all duration-150",
                      active
                        ? "bg-accent-soft text-accent"
                        : "text-ink-2 hover:bg-canvas hover:text-ink",
                    )}
                  >
                    {active && (
                      <span className="absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-accent" />
                    )}
                    <Icon className={cn("h-[17px] w-[17px] transition-colors", active ? "text-accent" : "text-ink-3 group-hover:text-ink-2")} />
                    <span className="flex-1">{item.label}</span>
                    {item.href === "/jobs" && jobs.length > 0 && (
                      <span
                        className={cn(
                          "rounded-full px-1.5 py-0.5 text-[10px] font-semibold leading-3 tabular-nums",
                          active ? "bg-accent-4 text-accent" : "bg-canvas text-ink-3",
                        )}
                      >
                        {jobs.length}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Active runs footer */}
      <div className="shrink-0 p-3">
        <div className="rounded-xl border border-line bg-paper p-3 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-4">
              Active runs
            </span>
            <span className={cn("relative flex h-2 w-2", activeRuns.length > 0 ? "" : "opacity-0")}>
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-live/60" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-live" />
            </span>
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="font-serif text-2xl font-semibold leading-none tabular-nums text-ink">
              {activeRuns.length}
            </span>
            <span className="text-[12px] tabular-nums text-muted">{topProgress}%</span>
          </div>
          <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-canvas">
            <div
              className="h-full rounded-full bg-accent transition-all duration-500"
              style={{ width: `${topProgress}%` }}
            />
          </div>
          <div className="mt-2.5 flex items-center gap-1.5 text-[11px] text-muted">
            <span className={cn("h-1.5 w-1.5 rounded-full", demoMode ? "bg-muted" : "bg-live")} />
            {demoMode ? "Demo data" : "Live backend"}
          </div>
        </div>
      </div>
    </aside>
  );
}
