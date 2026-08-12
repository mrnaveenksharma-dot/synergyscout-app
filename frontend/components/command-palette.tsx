"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Command } from "cmdk";
import {
  Briefcase,
  Moon,
  Plus,
  Settings,
  Sun,
  User,
} from "lucide-react";
import { fetchCandidates, fetchJobs } from "@/lib/api";
import { scoreColor } from "@/lib/utils";
import { useAppStore } from "@/stores/app";
import { Badge } from "./ui/badge";

const toneMap: Record<string, "slate" | "emerald" | "amber" | "blue" | "red"> = {
  slate: "slate",
  emerald: "emerald",
  amber: "amber",
  blue: "blue",
  red: "red",
};

export function CommandPalette() {
  const router = useRouter();
  const open = useAppStore((s) => s.commandPaletteOpen);
  const setOpen = useAppStore((s) => s.setCommandPaletteOpen);
  const toggleTheme = useAppStore((s) => s.toggleTheme);
  const theme = useAppStore((s) => s.theme);
  const openCandidate = useAppStore((s) => s.openCandidate);
  const setNewJobDialogOpen = useAppStore((s) => s.setNewJobDialogOpen);

  const [search, setSearch] = React.useState("");

  const { data: candidateData } = useQuery({
    queryKey: ["palette-candidates", search],
    queryFn: () =>
      fetchCandidates({
        search: search || undefined,
        limit: 8,
      }),
    enabled: open,
  });

  const { data: jobData } = useQuery({
    queryKey: ["palette-jobs"],
    queryFn: () => fetchJobs(8, 0),
    enabled: open,
  });

  React.useEffect(() => {
    if (!open) setSearch("");
  }, [open]);

  React.useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        setOpen(!open);
      }
    };
    document.addEventListener("keydown", down);
    return () => document.removeEventListener("keydown", down);
  }, [open, setOpen]);

  if (!open) return null;

  const goTo = (href: string) => {
    setOpen(false);
    router.push(href);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 px-4 pt-[15vh] backdrop-blur-sm"
      onClick={() => setOpen(false)}
    >
      <div className="w-full max-w-lg" onClick={(e) => e.stopPropagation()}>
        <Command label="Command palette" shouldFilter={false}>
          <div cmdk-input-wrapper="">
            <span className="text-slate-400">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.3-4.3" />
              </svg>
            </span>
            <Command.Input
              placeholder="Search candidates, jobs, or run an action…"
              value={search}
              onValueChange={setSearch}
              autoFocus
            />
          </div>

          <Command.List>
            <Command.Empty>No results found.</Command.Empty>

            <Command.Group heading="Actions">
              <Command.Item
                onSelect={() => {
                  setNewJobDialogOpen(true);
                  setOpen(false);
                }}
              >
                <Plus className="h-4 w-4 text-slate-400" />
                Create new job
                <span className="ml-auto text-xs text-slate-400">⌘N</span>
              </Command.Item>
              <Command.Item onSelect={() => toggleTheme()}>
                {theme === "dark" ? (
                  <Sun className="h-4 w-4 text-slate-400" />
                ) : (
                  <Moon className="h-4 w-4 text-slate-400" />
                )}
                Toggle dark mode
              </Command.Item>
              <Command.Item onSelect={() => goTo("/jobs")}>
                <Briefcase className="h-4 w-4 text-slate-400" />
                Browse jobs
              </Command.Item>
              <Command.Item onSelect={() => goTo("/settings")}>
                <Settings className="h-4 w-4 text-slate-400" />
                Settings
              </Command.Item>
            </Command.Group>

            <Command.Group heading="Candidates">
              {candidateData?.items.slice(0, 6).map((candidate) => (
                <Command.Item
                  key={candidate.id}
                  value={`candidate ${candidate.full_name} ${candidate.headline} ${candidate.current_company ?? ""}`}
                  onSelect={() => {
                    openCandidate(candidate.id);
                    setOpen(false);
                  }}
                >
                  <User className="h-4 w-4 text-slate-400" />
                  <div className="min-w-0 flex-1">
                    <span className="block truncate">{candidate.full_name}</span>
                    <span className="block truncate text-xs text-slate-400">
                      {candidate.headline}
                      {candidate.current_company
                        ? ` · ${candidate.current_company}`
                        : ""}
                    </span>
                  </div>
                  <Badge tone={toneMap[scoreColor(candidate.fit_score)]} className="font-mono tabular-nums">
                    {candidate.fit_score}
                  </Badge>
                </Command.Item>
              ))}
              {candidateData && candidateData.items.length === 0 && (
                <Command.Item disabled>No candidates found.</Command.Item>
              )}
            </Command.Group>

            <Command.Group heading="Jobs">
              {jobData?.items.slice(0, 6).map((job) => (
                <Command.Item
                  key={job.id}
                  value={`job ${job.title}`}
                  onSelect={() => goTo(`/jobs/${job.id}`)}
                >
                  <Briefcase className="h-4 w-4 text-slate-400" />
                  <span className="min-w-0 flex-1 truncate">{job.title}</span>
                  <span className="font-mono text-xs text-slate-400">
                    {job.status}
                  </span>
                </Command.Item>
              ))}
            </Command.Group>
          </Command.List>

          <div cmdk-footer="">
            <span>↑↓ navigate</span>
            <span>↵ select</span>
            <span>esc close</span>
            <span className="ml-auto">Synergy Scout</span>
          </div>
        </Command>
      </div>
    </div>
  );
}
