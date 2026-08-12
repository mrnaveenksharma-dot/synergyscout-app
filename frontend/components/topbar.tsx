"use client";

import * as React from "react";
import { Plus, Search } from "lucide-react";
import { useAppStore } from "@/stores/app";
import { Button } from "./ui/button";
import { ThemeToggle } from "./theme-toggle";

export function Topbar() {
  const setCommandPaletteOpen = useAppStore((s) => s.setCommandPaletteOpen);
  const setNewJobDialogOpen = useAppStore((s) => s.setNewJobDialogOpen);

  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b border-slate-200 bg-white px-6 dark:border-slate-800 dark:bg-slate-900">
      <button
        type="button"
        onClick={() => setCommandPaletteOpen(true)}
        className="group flex h-9 w-full max-w-sm items-center gap-2.5 rounded-lg border border-slate-200 bg-slate-50 px-3 text-sm text-slate-400 transition-colors hover:border-slate-300 hover:text-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-light/50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-500 dark:hover:border-slate-600"
      >
        <Search className="h-4 w-4" />
        <span className="flex-1 text-left">Search jobs, candidates…</span>
        <kbd className="hidden rounded border border-slate-300 bg-white px-1.5 font-mono text-[10px] text-slate-500 sm:inline-block dark:border-slate-600 dark:bg-slate-900 dark:text-slate-400">
          ⌘K
        </kbd>
      </button>

      <div className="ml-auto flex items-center gap-2">
        <Button size="sm" onClick={() => setNewJobDialogOpen(true)}>
          <Plus className="h-4 w-4" />
          New job
        </Button>
        <ThemeToggle />
      </div>
    </header>
  );
}
