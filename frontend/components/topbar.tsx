"use client";

import * as React from "react";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Bell, Plus, Search } from "lucide-react";
import { useAppStore } from "@/stores/app";
import { useSettingsStore } from "@/stores/settings";
import { fetchJobs } from "@/lib/api";
import { ThemeToggle } from "./theme-toggle";

// Human-readable page title from the current path.
function pageTitle(path: string): string {
  if (path === "/") return "Dashboard";
  if (path.startsWith("/jobs")) return "Jobs";
  if (path.startsWith("/talent-pool")) return "Talent Pool";
  if (path.startsWith("/runs")) return "Sourcing Runs";
  if (path.startsWith("/outreach")) return "Outreach";
  if (path.startsWith("/reports")) return "Reports";
  if (path.startsWith("/settings")) return "Settings";
  return "Synergy Scout";
}

const ACTIVE = ["QUEUED", "PARSING", "SOURCING"];

export function Topbar() {
  const pathname = usePathname();
  const setCommandPaletteOpen = useAppStore((s) => s.setCommandPaletteOpen);
  const setNewJobDialogOpen = useAppStore((s) => s.setNewJobDialogOpen);
  const demoMode = useSettingsStore((s) => s.demoMode);

  const { data } = useQuery({ queryKey: ["jobs"], queryFn: () => fetchJobs(50, 0) });
  const jobs = data?.items ?? [];
  const activeRuns = jobs.filter((j) => ACTIVE.includes(j.status));

  return (
    <header className="sticky top-0 z-40 flex h-16 shrink-0 items-center gap-4 border-b border-line bg-surface/90 px-6 backdrop-blur-md">
      <h1 className="font-serif text-[17px] font-medium tracking-tight text-ink">{pageTitle(pathname)}</h1>

      <button
        type="button"
        onClick={() => setCommandPaletteOpen(true)}
        className="group ml-4 hidden h-9 w-full max-w-md items-center gap-2.5 rounded-[10px] border border-line bg-paper px-3 text-sm text-ink-3 transition-colors hover:border-ink-4/60 hover:bg-white hover:text-ink-2 md:flex"
      >
        <Search className="h-4 w-4" />
        <span className="flex-1 text-left">Search jobs, candidates…</span>
        <kbd className="rounded border border-line bg-surface px-1.5 font-mono text-[10px] text-ink-3">
          ⌘K
        </kbd>
      </button>

      <div className="ml-auto flex items-center gap-2">
        <button
          type="button"
          onClick={() => setNewJobDialogOpen(true)}
          className="flex h-9 items-center gap-1.5 rounded-[10px] bg-accent px-3.5 text-[12.5px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]"
        >
          <Plus className="h-4 w-4" />
          <span className="hidden sm:block">New Job</span>
        </button>

        <button
          type="button"
          className="relative flex h-9 w-9 items-center justify-center rounded-[10px] text-ink-3 transition-colors hover:bg-canvas hover:text-ink"
        >
          <Bell className="h-[18px] w-[18px]" />
          {activeRuns.length > 0 && (
            <span className="absolute right-2 top-2 h-1.5 w-1.5 rounded-full bg-live" />
          )}
        </button>

        <ThemeToggle />

        <div className="ml-1 flex h-8 w-8 items-center justify-center rounded-full bg-accent-soft text-[12px] font-semibold text-accent">
          {demoMode ? "D" : "S"}
        </div>
      </div>
    </header>
  );
}
