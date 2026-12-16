"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { BarChart3, Briefcase, FolderOpen, LayoutDashboard, Send, Settings, Users, Zap, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";
import { fetchJobs } from "@/lib/api";
import { useSettingsStore } from "@/stores/settings";

interface NavItem { href: string; label: string; icon: React.ComponentType<{ className?: string }>; match: (p: string) => boolean; }
interface NavGroup { label: string; items: NavItem[]; }
const NAV_GROUPS: NavGroup[] = [
  { label: "Workspace", items: [{ href: "/", label: "Overview", icon: LayoutDashboard, match: (p) => p === "/" }] },
  { label: "Discover talent", items: [
    { href: "/jobs", label: "Job requirements", icon: Briefcase, match: (p) => p.startsWith("/jobs") },
    { href: "/candidates", label: "Candidates", icon: Users, match: (p) => p.startsWith("/candidates") },
    { href: "/talent-pool", label: "Talent library", icon: FolderOpen, match: (p) => p.startsWith("/talent-pool") },
    { href: "/runs", label: "Sourcing activity", icon: Zap, match: (p) => p.startsWith("/runs") },
  ]},
  { label: "Relationships", items: [{ href: "/outreach", label: "Outreach", icon: Send, match: (p) => p.startsWith("/outreach") }] },
  { label: "Performance", items: [{ href: "/reports", label: "Insights & reports", icon: BarChart3, match: (p) => p.startsWith("/reports") }] },
  { label: "Workspace admin", items: [{ href: "/settings", label: "Settings", icon: Settings, match: (p) => p.startsWith("/settings") }] },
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
    <aside className="flex w-64 shrink-0 flex-col border-r border-[hsl(var(--rail-hairline))] bg-[hsl(var(--rail))] text-[hsl(var(--rail-ink))]">
      <div className="flex h-[76px] shrink-0 items-center gap-3 border-b border-[hsl(var(--rail-hairline))] px-5">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-400 to-violet-600 text-white shadow-lg shadow-indigo-950/30">
          <Sparkles className="h-5 w-5" />
        </div>
        <div className="leading-tight">
          <div className="text-[16px] font-bold tracking-tight text-white">Synergy Scout</div>
          <div className="mt-1 text-[9px] font-semibold uppercase tracking-[.19em] text-[hsl(var(--rail-muted))]">Recruitment intelligence</div>
        </div>
      </div>
      <nav className="flex-1 space-y-7 overflow-y-auto px-3 py-6">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="px-3 pb-2 text-[9px] font-bold uppercase tracking-[.18em] text-slate-500">{group.label}</div>
            <div className="space-y-1">
              {group.items.map((item) => {
                const active = item.match(pathname);
                const Icon = item.icon;
                return (
                  <Link key={item.href} href={item.href} className={cn(
                    "group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-[12.5px] font-medium transition-all duration-150",
                    active ? "bg-indigo-500/15 text-indigo-200 ring-1 ring-inset ring-indigo-400/20" : "text-slate-400 hover:bg-white/[.06] hover:text-white",
                  )}>
                    {active && <span className="absolute inset-y-2 left-0 w-[3px] rounded-r-full bg-indigo-400" />}
                    <Icon className={cn("h-[17px] w-[17px]", active ? "text-indigo-300" : "text-slate-500 group-hover:text-slate-200")} />
                    <span className="flex-1">{item.label}</span>
                    {item.href === "/jobs" && jobs.length > 0 && <span className="rounded-md bg-white/10 px-1.5 py-0.5 text-[10px] tabular-nums text-slate-300">{jobs.length}</span>}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>
      <div className="shrink-0 border-t border-[hsl(var(--rail-hairline))] p-4">
        <div className="rounded-xl border border-white/10 bg-white/[.045] p-3.5">
          <div className="flex items-center justify-between text-[9px] font-bold uppercase tracking-[.16em] text-slate-500">
            <span>Sourcing engine</span>
            <span className={cn("h-2 w-2 rounded-full", activeRuns.length ? "animate-pulse bg-emerald-400" : "bg-slate-600")} />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-semibold tabular-nums text-white">{activeRuns.length}</span>
            <span className="text-[11px] text-slate-400">active runs</span>
            <span className="ml-auto text-[11px] tabular-nums text-slate-500">{topProgress}%</span>
          </div>
          <div className="mt-2 h-1 w-full overflow-hidden rounded-full bg-white/10">
            <div className="h-full rounded-full bg-gradient-to-r from-indigo-400 to-violet-400 transition-all duration-500" style={{ width: `${topProgress}%` }} />
          </div>
          <div className="mt-3 flex items-center gap-2 text-[10px] text-slate-500">
            <span className={cn("h-1.5 w-1.5 rounded-full", demoMode ? "bg-amber-400" : "bg-emerald-400")} />
            {demoMode ? "Demo mode enabled" : "Connected to live database"}
          </div>
        </div>
      </div>
    </aside>
  );
}
