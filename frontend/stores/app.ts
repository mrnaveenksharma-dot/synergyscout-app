"use client";

import { create } from "zustand";

type Theme = "dark" | "light";

interface AppState {
  theme: Theme;
  selectedCandidateId: string | null;
  commandPaletteOpen: boolean;
  selectedJobId: string | null;
  newJobDialogOpen: boolean;
  setTheme: (theme: Theme) => void;
  toggleTheme: () => void;
  openCandidate: (id: string | null) => void;
  closeCandidate: () => void;
  setCommandPaletteOpen: (open: boolean) => void;
  setSelectedJobId: (id: string | null) => void;
  setNewJobDialogOpen: (open: boolean) => void;
}

const THEME_KEY = "synergyscout:theme";

function getInitialTheme(): Theme {
  if (typeof window === "undefined") return "light";
  const stored = window.localStorage.getItem(THEME_KEY);
  if (stored === "light" || stored === "dark") return stored;
  return "light";
}

export const useAppStore = create<AppState>()((set) => ({
  theme: "light",
  selectedCandidateId: null,
  commandPaletteOpen: false,
  selectedJobId: null,
  newJobDialogOpen: false,

  setTheme: (theme) => {
    if (typeof window !== "undefined") {
      window.localStorage.setItem(THEME_KEY, theme);
      document.documentElement.classList.toggle("dark", theme === "dark");
    }
    set({ theme });
  },

  toggleTheme: () =>
    set((state) => {
      const next = state.theme === "dark" ? "light" : "dark";
      if (typeof window !== "undefined") {
        window.localStorage.setItem(THEME_KEY, next);
        document.documentElement.classList.toggle("dark", next === "dark");
      }
      return { theme: next };
    }),

  openCandidate: (id) => set({ selectedCandidateId: id }),
  closeCandidate: () => set({ selectedCandidateId: null }),
  setCommandPaletteOpen: (open) => set({ commandPaletteOpen: open }),
  setSelectedJobId: (id) => set({ selectedJobId: id }),
  setNewJobDialogOpen: (open) => set({ newJobDialogOpen: open }),
}));

export function initTheme(): void {
  if (typeof window === "undefined") return;
  const stored = window.localStorage.getItem(THEME_KEY);
  const theme: Theme =
    stored === "light" || stored === "dark" ? stored : "light";
  document.documentElement.classList.toggle("dark", theme === "dark");
}

export { getInitialTheme, THEME_KEY };
