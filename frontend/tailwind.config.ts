import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
    "./stores/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Warm editorial design system — driven by CSS vars in globals.css
        paper: "hsl(var(--paper) / <alpha-value>)",
        canvas: "hsl(var(--canvas) / <alpha-value>)",
        surface: "hsl(var(--surface) / <alpha-value>)",
        ink: "hsl(var(--ink) / <alpha-value>)",
        "ink-soft": "hsl(var(--ink-soft) / <alpha-value>)",
        "ink-2": "hsl(var(--ink-2) / <alpha-value>)",
        "ink-3": "hsl(var(--ink-3) / <alpha-value>)",
        "ink-4": "hsl(var(--ink-4) / <alpha-value>)",
        muted: "hsl(var(--muted) / <alpha-value>)",
        hairline: "hsl(var(--hairline) / <alpha-value>)",
        line: "hsl(var(--line) / <alpha-value>)",
        "line-2": "hsl(var(--line-2) / <alpha-value>)",
        accent: "hsl(var(--accent) / <alpha-value>)",
        "accent-ink": "hsl(var(--accent-ink) / <alpha-value>)",
        "accent-2": "hsl(var(--accent-2) / <alpha-value>)",
        "accent-soft": "hsl(var(--accent-soft) / <alpha-value>)",
        "accent-3": "hsl(var(--accent-3) / <alpha-value>)",
        "accent-4": "hsl(var(--accent-4) / <alpha-value>)",
        rail: "hsl(var(--rail) / <alpha-value>)",
        "rail-ink": "hsl(var(--rail-ink) / <alpha-value>)",
        "rail-muted": "hsl(var(--rail-muted) / <alpha-value>)",
        "rail-hairline": "hsl(var(--rail-hairline) / <alpha-value>)",
        "rail-active": "hsl(var(--rail-active) / <alpha-value>)",
        live: "hsl(var(--live) / <alpha-value>)",
      },
      fontFamily: {
        sans: ["var(--font-inter)", "Inter", "system-ui", "sans-serif"],
        serif: ["var(--font-serif)", "Fraunces", "ui-serif", "Georgia", "serif"],
        mono: ["var(--font-mono)", "JetBrains Mono", "ui-monospace", "monospace"],
      },
      boxShadow: {
        // Warm soft elevation — cards lift subtly off the paper.
        card: "0 1px 2px rgba(34, 30, 25, 0.04), 0 4px 16px rgba(34, 30, 25, 0.05)",
        "card-hover": "0 2px 4px rgba(34, 30, 25, 0.05), 0 12px 28px rgba(34, 30, 25, 0.09)",
        lift: "0 2px 4px rgba(34, 30, 25, 0.05), 0 12px 28px rgba(34, 30, 25, 0.09)",
        drawer: "-24px 0 60px -20px rgba(34, 30, 25, 0.22)",
        popover: "0 8px 24px -8px rgba(34, 30, 25, 0.18)",
        pop: "0 4px 12px rgba(34, 30, 25, 0.08), 0 20px 48px rgba(34, 30, 25, 0.14)",
      },
    },
  },
  plugins: [],
};

export default config;
