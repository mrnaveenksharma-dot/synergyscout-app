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
  ListChecks,
  Send,
  Settings,
  Sparkles,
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
  badge?: string;
}

interface NavGroup {
  label: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: "Overview",
    items: [
      {
        href: "/",
        label: "Dashboard",
        icon: LayoutDashboard,
        match: (p) => p === "/",
      },
    ],
  },
  {
    label: "Sourcing",
    items: [
      {
        href: "/jobs",
        label: "Jobs",
        icon: Briefcase,
        match: (p) => p.startsWith("/jobs"),
      },
      {
        href: "/talent-pool",
        label: "Talent pool",
        icon: FolderOpen,
        match: (p) => p.startsWith("/talent-pool"),
      },
      {
        href: "/runs",
        label: "Sourcing runs",
        icon: Zap,
        match: (p) => p.startsWith("/runs"),
      },
    ],
  },
  {
    label: "Outreach",
    items: [
      {
        href: "/outreach",
        label: "Outreach",
        icon: Send,
        match: (p) => p.startsWith("/outreach"),
      },
    ],
  },
  {
    label: "Intelligence",
    items: [
      {
        href: "/reports",
        label: "Reports",
        icon: BarChart3,
        match: (p) => p.startsWith("/reports"),
      },
    ],
  },
  {
    label: "System",
    items: [
      {
        href: "/settings",
        label: "Settings",
        icon: Settings,
        match: (p) => p.startsWith("/settings"),
      },
    ],
  },
];

const ACTIVE = ["QUEUED", "PARSING", "SOURCING"];

export function Sidebar() {
  const pathname = usePathname();
  const demoMode = useSettingsStore((s) => s.demoMode);
  const [openGroups, setOpenGroups] = React.useState<Record<string, boolean>>({});

  const { data } = useQuery({
    queryKey: ["jobs"],
    queryFn: () => fetchJobs(50, 0),
  });

  const jobs = data?.items ?? [];
  const activeRuns = jobs.filter((j) => ACTIVE.includes(j.status));
  const topProgress = activeRuns.length
    ? Math.max(...activeRuns.map((j) => j.progress))
    : 0;

  const toggleGroup = (label: string) =>
    setOpenGroups((prev) => ({ ...prev, [label]: !prev[label] }));

  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-midnight-950">
      {/* Brand */}
      <div className="flex h-14 shrink-0 items-center gap-2.5 px-5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-brand-light to-midnight-600 text-white shadow-sm">
          <Sparkles className="h-4 w-4" />
        </div>
        <div className="leading-tight">
          <div className="text-sm font-semibold tracking-tight text-slate-900 dark:text-white">
            Synergy Scout
          </div>
          <div className="text-[10px] font-medium uppercase tracking-widest text-slate-400 dark:text-slate-500">
            Sourcing OS
          </div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 space-y-4 overflow-y-auto px-3 py-3">
        {NAV_GROUPS.map((group) => {
          const collapsed = openGroups[group.label] === true;
          return (
            <div key={group.label}>
              <button
                type="button"
                onClick={() => toggleGroup(group.label)}
                className="flex w-full items-center justify-between px-2 text-[10px] font-semibold uppercase tracking-widest text-slate-400 transition-colors hover:text-slate-600 dark:text-slate-500 dark:hover:text-slate-300"
              >
                {group.label}
                <ChevronDown
                  className={cn(
                    "h-3 w-3 transition-transform",
                    collapsed && "rotate-180",
                  )}
                />
              </button>
              <div className="mt-1 space-y-0.5">
                {group.items.map((item) => {
                  const active = item.match(pathname);
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={cn(
                        "flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] font-medium transition-colors",
                        active
                          ? "bg-midnight-800 text-white dark:bg-slate-800 dark:text-white"
                          : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100",
                      )}
                    >
                      <Icon className="h-4 w-4" />
                      <span className="flex-1">{item.label}</span>
                      {item.href === "/jobs" && jobs.length > 0 && (
                        <span className="rounded-full bg-slate-200/80 px-1.5 font-mono text-[10px] tabular-nums text-slate-500 dark:bg-slate-700 dark:text-slate-300">
                          {jobs.length}
                        </span>
                      )}
                    </Link>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      {/* Active sourcing runs */}
      <div className="shrink-0 border-t border-slate-200 p-3 dark:border-slate-800">
        <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-600 dark:text-slate-300">
              Active sourcing runs
            </span>
            <span
              className={cn(
                "relative flex h-1.5 w-1.5",
                activeRuns.length > 0 ? "" : "opacity-0",
              )}
            >
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400" />
              <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-500" />
            </span>
          </div>
          <div className="mt-1 flex items-center gap-2">
            <ListChecks className="h-3.5 w-3.5 text-slate-400" />
            <span className="font-mono text-sm font-semibold tabular-nums text-slate-900 dark:text-white">
              {activeRuns.length}
            </span>
            <span className="text-[11px] text-slate-500 dark:text-slate-400">
              runs · {topProgress}%
            </span>
          </div>
          <div className="mt-2 h-1 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
            <div
              className="h-full rounded-full bg-gradient-to-r from-brand-light to-emerald-500 transition-all duration-500"
              style={{ width: `${topProgress}%` }}
            />
          </div>
          <div className="mt-1.5 flex items-center gap-1 text-[10px] text-slate-400">
            <span className="h-1 w-1 rounded-full bg-emerald-500" />
            {demoMode ? "Demo data" : "Live backend"}
          </div>
        </div>
      </div>
    </aside>
  );
}
