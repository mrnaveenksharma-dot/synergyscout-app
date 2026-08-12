# CONTINUATION NOTE — Synergy Scout (STATUS UPDATE)

**This note supersedes the earlier "REMAINING" list.** The frontend redesign to a
professional Greenhouse-style SaaS UI is COMPLETE and verified. Read this if a new
session needs context.

Project root: `/Users/naveen/Documents/Business Development Tool/synergyscout`

## ⚠️ OPEN ITEMS
- **OpenAI-compatible LLM provision is wired** (see "What was just finished" below).
  It is OPTIONAL and unset by default — the backend uses api.openai.com when
  `OPENAI_BASE_URL` is empty. The user will supply their own base URL + key
  (e.g. a local OmniRouter gateway) via Settings → AI / LLM provider or `backend/.env`.
  Do NOT hardcode a specific provider.
- **`npm run dev` and `npm run build` conflict**: building while the dev server is
  running on the same `.next` dir corrupts the dev server's module cache (errors like
  `Cannot find module './476.js'`). Fix: stop dev, `rm -rf frontend/.next`, restart.
  Do NOT run `npm run build` while dev is live.
- Phase 2 roadmap (scorecards, client portals) per `docs/ui-spec.md` — kanban is done.

## What was just finished (OpenAI-compatible LLM provision, Ollama removed)
- **Removed the local Llama/Ollama setup entirely**: `ollama rm llama3.2:1b` (model
  deleted) and `brew services stop ollama` (service stopped). No local model remains.
- **Backend** (`app/core/config.py`): `OPENAI_BASE_URL` (default `None` → api.openai.com)
  and `OPENAI_CHAT_MODEL` (default `None` → gpt-4o-mini) are now OPTIONAL. Empty env
  values resolve to the defaults.
- **`app/utils/llm.py`**: OpenAI client uses the configured base URL; empty base URL
  falls back to api.openai.com. Local/compatible endpoints that reject
  `response_format` are retried without it.
- **`app/services/key_tester.py`** + **`app/api/v1/endpoints/settings.py`**: the OpenAI
  probe hits the configured (or passed) base URL; `POST /settings/test-key` accepts an
  optional `base_url`. Empty API key is allowed for the `openai` probe (local gateways
  like OmniRouter list models keylessly).
- **Frontend** (`components/ui/model-picker.tsx` + `app/settings/page.tsx`): Settings →
  "AI / LLM provider" card has a **Fetch models** button that lists every model the
  endpoint exposes (works with no API key for local gateways) and a **searchable
  dropdown** to filter and pick a model. Tested live against OmniRouter
  (http://localhost:20128/v1): 556 models fetched, search filters, selection fills the
  chat-model field. Base URL + chat model are persisted; provider is not hardcoded.
- Verified: pytest 30 passing, ruff clean, `npm run typecheck` + `npm run build` pass,
  headless-Chrome flow (set URL → Fetch → search → select) confirmed end-to-end.

## UI spec
Full Greenhouse-style design spec written to `docs/ui-spec.md` (dashboard, pipeline,
mapping interface, micro-interactions).

## What was just finished (Dashboard + Pipeline board)
- **Dashboard rewrite** (`app/page.tsx`): 4 dense metric cards (Total sourcing runs w/
  sparkline + delta, Active candidates w/ sourced·mapped breakdown, Match rate w/
  segmented band bar, Avg time-to-hire w/ sparkline) + 12-col hub: Pipeline board
  (8 cols) + right Context Panel (4 cols).
- **Pipeline board** (`components/dashboard/pipeline-board.tsx`): 5-stage kanban
  (Sourced → Mapped → Reviewed → Contacted → Interviewing), per-stage count + conversion
  bar, HTML5 drag-and-drop between stages (needs the drag-pause so state flushes),
  ≥80/<80/all filter chips, Compact density toggle. Columns have `data-stage` hooks.
- **Candidate Profile Card** (`components/dashboard/candidate-card.tsx`): avatar/name/
  title·company/location, SVG match ring, top-3 skill chips, verified badge,
  Map-to-job dropdown (per-job match %), hover Email/Slack quick actions, drag handle.
  Click opens the existing candidate drawer.
- **Context Panel** (`components/dashboard/context-panel.tsx`) + **Live Feed**
  (`components/dashboard/live-feed.tsx`): Recent jobs w/ fill-rate bars (targets from
  `mockJobTargets`), auto-updating live feed (pause/resume, teal highlight sweep),
  Verified contacts count + Export/Pipeline actions.
- **Shared bits**: `metric-card.tsx`, `sparkline.tsx` (pure SVG), `match-ring.tsx`.
- Data: added `PIPELINE_STAGES`, `mockPipelineAssignment`, `mockCandidateSkills`,
  `mockJobTargets`, `hasVerifiedContact()` to `lib/mockData.ts`.

## Verified
- `npm run typecheck` + `npm run build` pass (7 routes).
- Headless Chrome (CDP, real timers): dashboard renders all 8 candidate cards, live
  feed populates, Map-to-job menu works, candidate drawer opens with full detail,
  drag-and-drop moves cards between columns. No client console errors.
- Smoke test: /, /jobs, /candidates, /settings all 200.

## How to verify pages in a headless browser (no playwright needed)
```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new \
  --disable-gpu --no-sandbox --remote-debugging-port=9222 \
  --user-data-dir=/tmp/chrome_cdp_profile about:blank &
# then a Node script (global WebSocket) connects to http://localhost:9222/json/list,
# uses Runtime.evaluate + awaitPromise, listens for Runtime.exceptionThrown.
```

## State
- Dev server running at http://localhost:3000 (log: `/tmp/synergyscout_dev.log`).
- Backend: 28 passing pytest tests, ruff clean. Frontend: `npm run build` passes.

## What was just finished (frontend redesign)
- **Shell**: light-first SaaS layout. Sidebar (Dashboard / Jobs / Candidates / Settings),
  topbar (⌘K search, "New job" button, theme toggle). Theme now defaults to LIGHT.
- **Dashboard** (`app/page.tsx`): stat cards (active sourcing, candidates sourced,
  verified contacts, avg fit score), live sourcing terminals, recent jobs table (clickable).
- **Jobs** (`app/jobs/page.tsx` + `app/jobs/[id]/page.tsx`): clickable job records, job
  detail page with status/progress, "Run sourcing", sourcing terminal, that job's
  candidates (opens drawer), collapsible JD.
- **Candidates** + **Candidate Drawer**: redesigned (AI summary, fit ring, rationale,
  verified contacts w/ source badges + confidence, career links, shortlist/reject).
- **Settings** (`app/settings/page.tsx`): API base URL, demo-mode toggle, Test connection
  (hits /health), Reset, masked API-key inputs (exa/serper/hunter/github/openai),
  pipeline service toggles (xray, github, linkedinViaExa, crawl4ai, camoufox, email
  verification, premium fallback). Persisted via zustand in `stores/settings.ts` and
  consumed by `lib/api.ts`.
- **Command palette**: jobs route to `/jobs/[id]`, Settings nav added, "Create new job"
  opens the NewJobDialog.
- Deleted dead components: `job-card.tsx`, `new-job-form.tsx`.
- **Fixed the "62 candidates" dummy feel**: `lib/mockData.ts` now links jobs→candidates
  via `mockJobCandidateIds`; counts are coherent across dashboard/jobs/detail/terminal.

## Verified
- `npm run build` passes (6 routes: /, /candidates, /jobs, /jobs/[id], /settings).
- Smoke test: /, /jobs, /jobs/job_py_bangalore, /candidates, /settings all return 200.

## Backend (recent work — provider federation, no LinkedIn automation)
- FastAPI + pgvector backend in `backend/`, 28 passing pytest tests, ruff clean.
- **Provider Federation** (`app/services/providers.py`): free-tier-aware pooling of
  people data (Apollo 100/day, People Data Labs 100/mo, Coresignal 250/mo), email
  verification (Hunter, QuickEmailVerify, MyEmailVerifier, ZeroBounce, BillionVerify)
  and SERP (Serper 2500/mo, Bright Data 5000/mo). `people_search()`, `enrich_person()`,
  `verify_email()`, `serp_search()` fail over across providers as quotas are consumed;
  usage is persisted to `~/.synergyscout/provider_quota.json`. A provider is active
  only when its key is set in `.env`.
- Pipeline wired to federation: `xray.py` delegates to `serp_search()` (Serper→Bright
  Data), `waterfall.py` uses the federated `verify_email()` chain instead of a direct
  Hunter call, `pipeline.py` adds people-provider sourcing + `people_record` handling,
  `normalizer.py` prefers provider fields. New endpoint `GET /api/v1/providers/status`
  reports remaining allowances (`app/api/v1/endpoints/providers.py`).
- **Key testing**: `app/services/key_tester.py` validates any provider API key using
  the cheapest possible probe (free balance/account endpoints where available, e.g.
  ZeroBounce getcredits, Hunter account, MyEmailVerifier getcredits, BillionVerify
  credits, PDL HEAD enrich, Apollo health_check, Bright Data zones). For OpenAI it
  calls `/v1/models` and returns the model list the key can access. Exposed via
  `POST /api/v1/settings/test-key` (`app/api/v1/endpoints/settings.py`).
- New API-key settings fields added (apollo, pdl, coresignal, quickemailverify,
  myemailverifier, zerobounce, billionverify, brightdata) in `frontend/stores/settings.ts`
  and `frontend/app/settings/page.tsx` — Settings UI now matches `.env.example`, and
  every key field has a **Test** button that validates the key live (OpenAI shows the
  accessible models inline).
- **Removed**: the human-facing "pacing governor" (`pacing.py`) — it existed to pace
  LinkedIn-session traffic; the secondary LinkedIn account plan is abandoned (LinkedIn
  demanded face/persona verification), so there is no ban-risk surface to pace.
- Note: `backend/` does NOT yet have a `/dashboard/stats` endpoint or `/settings`
  persistence endpoint — frontend uses demo aggregates when unreachable. If wiring to a
  live backend, those are the two gaps to add. Also `settings` currently only persists
  client-side.

## Next steps (suggested, not started)
1. Confirm/close the Settings page render bug via the headless-browser method (see OPEN ITEMS).
2. User review of the new UI — expect follow-up tweaks to look/feel.
3. Create free-tier accounts for the federated providers (Apollo, PDL, Coresignal,
   one or two email verifiers, optionally Bright Data) and wire keys via Settings or `.env`.
4. Wire real API keys via Settings → run against real Exa/Serper/Hunter/GitHub/OpenAI.
5. Add backend `/dashboard/stats` + `/settings` endpoints to match frontend.
6. Optionally commit to git (user hasn't asked yet).
7. Phase 2 rest (scorecards, client portals) per `docs/ui-spec.md` — kanban/pipeline is now DONE.

## Commands
- Launch app (double-click friendly): `start.sh` or `Launch Synergy Scout.command` at project root.
- Frontend dev: `cd "…/synergyscout/frontend" && npm run dev`
- Backend: `cd "…/synergyscout/backend" && source .venv/bin/activate && uvicorn app.main:app --reload`
- Build check: `npm run build` in frontend; `pytest` + `ruff check app tests` in backend.
