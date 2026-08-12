# AI-Powered Sourcing Engine — UI Specification
*Enterprise SaaS design system (Greenhouse/Ashby density) · Synergy Scout (Next.js 14 + Tailwind + shadcn/ui)*

---

## 0. Design Tokens (Global)

| Token | Value | Usage |
|---|---|---|
| `--bg` | `#F8FAFC` (slate-50) | App canvas |
| `--surface` | `#FFFFFF` | Cards, tables, panels |
| `--border` | `#E2E8F0` | Hairline dividers |
| `--text-primary` | `#0F172A` | Headings, data |
| `--text-muted` | `#64748B` | Labels, meta |
| `--brand` | `#2563EB` (blue-600) | Primary actions, active nav, links |
| `--accent` | `#0D9488` (teal-600) | "Live" indicators, AI-confidence, feed highlights |
| `--success` / `--warning` / `--danger` | `#059669` / `#D97706` / `#DC2626` | Match score ramp & status |

- **Typeface:** Inter. Base 13px (data-dense). Data points use `tabular-nums`. Monospace (`ui-monospace`) for IDs, URLs, JDs.
- **Radius:** 8px cards, 6px buttons/inputs, 4px tags/chips.
- **Shadows:** `0 1px 2px rgba(15,23,42,.04), 0 1px 3px rgba(15,23,42,.06)` — one level only, no floating cards.
- **Spacing:** 4px grid. Standard paddings: `p-3`/`p-4`. Card gaps `gap-3`.
- **Density:** 32px table rows, 36px compact buttons, 24px inputs.
- **Motion:** 150–250ms ease-out; only for state changes (never decorative looping except the sourcing terminal caret).
- **Theming:** Light default; dark supported via the same token map.

**Layout skeleton (all pages share this):** fixed 240px left rail · 56px top bar · content = 12-col grid with 16px gutters.

---

## 1. Global Navigation & Sidebar

**Layout:** 240px fixed left rail. Sections (collapsible groups):

1. **OVERVIEW** — Dashboard
2. **SOURCING** — Jobs · Candidates · Sourcing Runs
3. **INTELLIGENCE** — Reports
4. **SYSTEM** — Settings

**Component specs:**
- **Logo lockup:** 28px mark + "Synergy Scout" (semibold 14px), teal "LIVE" pulsing dot when the agent loop is running.
- **Nav item:** 32px tall, 8px radius, `text-muted` at rest → `text-primary` + brand-tint `bg-blue-50` + 2px brand left-rail inset when active. Icons 16px (`lucide`).
- **Collapsible groups:** chevron rotates; collapsed groups hide children.
- **Live status badge (nav footer, sticky):**
  - Teal dot + `Agent active · 24 found` (click → jumps to Sourcing Runs).
  - When idle: slate dot + `Agent idle · Start a run`.
- **Nav footer:** user avatar 24px + name + 12px role. 96px-wide "AI Confidence" mini-bar (see Top Bar).

---

## 2. Top Bar ("Command Center")

56px tall, surface white, bottom hairline. Left → right:

1. **Breadcrumb / page title** (e.g., "Jobs / Senior Backend Engineer").
2. **Global search** — 320px input, ⌘K hotkey. Results in a popover grouped by **Candidates / Jobs / Skills**, each row: 12px avatar, primary label, muted meta, right-aligned match chip. Footer: "Create new job…".
3. **Primary action:** `New Sourcing Run` — solid brand button, left of the bell. Opens the run dialog (job selector + stage toggles).
4. **Notification bell** — badge count (teal). Dropdown lists real-time alerts: *"Candidate matched to Senior Dev role (92%)"*, *"X-Ray query exhausted · 0 new"*, each with icon + time. "Mark all read" footer.
5. **AI Confidence Score** — compact widget: ring gauge (14px) + `AI confidence 84%`. This is the agent's self-reported certainty on the last completed run. Click → Reports.
6. **Theme toggle + avatar** menu (Profile / API keys / Sign out).

---

## 3. Main Dashboard (The "Hub")

Layout: 12-col grid, two visual bands.

**Band A — Top Metrics Row (4 cards, 3 cols each):**
1. **Total Sourcing Runs** — big number + delta chip ("+3 this week"), 16px trend sparkline.
2. **Active Candidates** — number + breakdown subline "132 sourced · 58 mapped".
3. **Match Rate %** — number + mini progress bar, segmented by band (≥80% emerald, 60–79 amber, <60 slate).
4. **Avg Time-to-Hire** — e.g. "12.4 days" + delta vs. prior run.

Each card: 8px radius, title 12px muted caps, value 28px semibold `tabular-nums`, one inline mini-chart (`recharts` sparkline). No empty space.

**Band B — Center (8 cols) + Right Context Panel (4 cols):**

*Center = Pipeline View (the hero).* Header row with title + stage filters + density toggle. Below, a 5-column Kanban:
- **Sourced** → **Mapped** → **Reviewed** → **Contacted** → **Interviewing**
- Column: 8px radius, `bg-slate-50`, header = stage name + count chip. Column height scrolls; each stage shows **conversion rate** under its header (e.g., "Mapped 58 · 44% conv.") so funnels read at a glance.
- Cards = Candidate Profile Card (Section 4).
- Drag-and-drop between stages (no auto-commit; see micro-interactions) with live conversion-rate recalculation on drop.
- **Empty/zero stage**: dashed-border placeholder with "+ drop candidate here".

*Right Context Panel (stacked, 4-col):*
1. **Recent Jobs** — compact list (6): title, status chip, **Fill Rate** progress bar (`8/12 filled · 67%`).
2. **Live Sourcing Feed** — scrolling list (auto-appends, auto-scrolls, newest at top) of AI discoveries. Row: 12px avatar, candidate name + source domain, right-aligned **match chip** (e.g., `92%`). New rows animate in with a teal flash + sound off by default. "Verified contact" rows get a green check icon. Top-right: Pause/Resume icon.
3. **Verified Contacts** — condensed count card + primary button: `Export contacts (34)` → downloads CSV. Secondary: `Open contact pipeline`.

---

## 4. Candidate Profile Card (The "Atom")

Height 84px, 8px radius, white surface, hairline border, hover shadow. Dense, 3 zones:

- **Left (identity):** 28px avatar (initials fallback), Name (semibold 13px, truncate), Current Title · Company (12px muted, truncate), Location + "Remote" tag.
- **Center (fit):** Match Score as a 32px ring gauge, colored by band (≥80 teal/emerald, 60–79 amber, <60 slate). Beside it the **fit driver** on one line, e.g., *"Python · FastAPI · 6y"* (top-3 matched skills as tiny chips).
- **Right (actions, revealed/always-visible):**
  - **Verified Contact** badge — green check chip `✓ verified` (or muted "unverified").
  - **Map to Job** dropdown — lists open jobs with match % per job; clicking a job triggers the Mapping interface (Section 5). Shows a confirm state `Mapped to X ✓`.
  - Status menu (shortlist / reject) + source-chip (LinkedIn · Exa).

**Hover state:** background `slate-50`, quick-action row fades in above the card — **Email** (paper-plane icon, triggers compose/verification) and **Slack** (opens deep-link), plus drag cursor.

Drag affordance: 2px top-edge brand border while dragging; ghost card at 0.5 opacity.

---

## 5. The "Mapping" Interface (Core Feature)

Opens as a full-height right drawer (or dedicated `/jobs/[id]/mapping` route), **split 50/50**, both panes scroll independently.

**Left pane — Candidate (AI-extracted):**
- Header: avatar, name, title, match ring, verified badge.
- Tabs: **Profile | Contacts | Source**.
  - Profile: summary, skills chips, experience timeline, education, links.
  - Contacts: verified emails/phones with confidence + source badge.
  - Source: raw profile URL, AI extraction confidence, last refreshed.
- Footer: quick actions (Email, Shortlist, Reject).

**Right pane — Job Requirements:**
- Job title, company, location, status.
- **Gap Analysis** (the visual centerpiece): table of **Required skills** with per-skill progress bars.
  - Bar color = candidate match (green = strong, amber = partial, slate = missing).
  - Missing skills highlighted with a "Needs development" tag and listed under a "Gaps to close" summary with suggested learning/alternatives.
- **AI Recommendation strip** (brand-tinted panel, top of right pane): *"Suggest mapping to: [Senior Backend Engineer] — 85% match · [Staff Python] — 72% match"* with **Apply** / **Dismiss** buttons per suggestion.
- Bottom: **Map to Job** primary button → confirmation toast → card moves to "Mapped" and the job's Fill Rate increments.

---

## 6. Micro-interactions (Flow: Discovery → Review → Action)

1. **New profile discovered** — feed row drops in with 200ms slide + teal flash on the dot; match chip pops (scale 1.15→1). Bell badge increments; notification: *"Candidate matched to X (92%)"*. If `match ≥ 85`, the card is pinned to the top of Sourced and the map-suggestion drawer fires once (non-modal, dismissible).
2. **Reviewing a card** — click → Mapping interface opens; the recommendation strip appears with a 300ms stagger animation.
3. **Mapping** — user clicks "Map to Job" → button morphs to a 400ms loading ring → success: card flies to the Mapped column, fill-rate bar animates, toast *"Mapped Ananya to Senior Backend Engineer"* with **Undo** (5s window).
4. **Drag & drop between stages** — on hover over a column, the column border tints brand; on drop, the stage count + conversion rate recalculate with a 150ms number roll. No auto-persist without a confirm on cross-column moves of **Contacted/Interviewing** (to prevent accidental "action taken" state changes).
5. **Verified contact discovery** — envelope icon pulses; green check chip slides in; the Verified Contacts count rolls up.
6. **Global search** — ⌘K opens, results type-ahead with a 150ms debounce; arrow keys navigate; Enter opens the selected item.
7. **Confidence score** — updates with a short count-up + subtle ring animation at the end of each run.
8. **Empty states** — zero candidates: dashed placeholder + "Run your first sourcing pass" CTA. Loading: skeleton rows (not spinners) with a shimmer at 1s.
9. **Errors** — inline banner with Retry; source-provider quota exhaustion shows an amber toast in the top-right ("Serper quota consumed · failed over to Bright Data").

---

## 7. Implementation Notes (for this repo)

- **Reuse existing:** `components/ui/*` (Card, Input, Button, Switch), zustand stores, `lib/api.ts` mock fallback, lucide icons, light-first theme.
- **New components:** `sidebar.tsx`, `topbar.tsx`, `pipeline-board.tsx`, `candidate-card.tsx`, `mapping-drawer.tsx`, `gap-analysis.tsx`, `live-feed.tsx`, `notification-center.tsx`.
- **Routing:** `/` (dashboard), `/jobs` + `/jobs/[id]`, `/candidates` + drawer, `/runs` (Sourcing Runs), `/reports`, `/settings`. Mapping = drawer overlay, no new route needed.
- **State:** add `sourcingRun` + `notifications` stores (persisted like `settings`); feed data flows from the existing `mockSourcingStatus`/sourcing terminal machinery.
- **Backend:** if wiring live data, add `/dashboard/stats` and `/settings` persistence endpoints (currently demo aggregates / client-side only).

---

*Status: specification. Implementation is a separate, subsequent effort.*
