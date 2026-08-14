# Synergy Scout — Sourcing Engine

> **Shortlists explained. Decisions supported.**

An automated recruitment & talent intelligence platform. High-throughput, AI-driven
sourcing engine that harvests talent, verifies contact details at near-zero API
cost, and renders candidates in a data-dense, keyboard-first Ashby/Greenhouse-style
interface.

```
Job Description
   │
   ▼
1. JD Parser & Search Matrix Generator (LLM + keyword fallback)
   │
   ├──────────────────────────────────┬───────────────────────────┐
   ▼                                  ▼                           ▼
2A. X-Ray Search (Serper.dev)    2B. GitHub API Sourcing     2C. Open Web
   │                                  │                           │
   └──────────────────────────────────┴───────────────────────────┘
   ▼
3. Profile Fetching
   └── LinkedIn  →  Exa API (stateless, never scraped directly)
   └── Web       →  Crawl4AI (async parse)
   └── Anti-bot  →  Camoufox stealth fallback (non-LinkedIn only)
   │
   ▼
4. Candidate Profile Normalizer (3D JSON object)
   │
   ▼
5. Waterfall Contact Resolution Engine
   ├── Step 5.1  Regex mining on extracted text
   ├── Step 5.2  GitHub commit-header parsing
   ├── Step 5.3  Domain pattern guessing + Hunter.io verification
   ├── Step 5.4  Mosint-style Gravatar / active-email check
   └── Step 5.5  Premium fallback (Apollo/Lusha) — high-fit only
   │
   ▼
6. Talent Lake (PostgreSQL + pgvector embeddings)
```

## Compliance guardrails (enforced in code)

- **Zero direct LinkedIn scraping** — `linkedin.com/in/*` is fetched statelessly via the **Exa API** only.
- **X-Ray discovery** is stateless via **Serper.dev** Boolean queries.
- **Non-LinkedIn URLs** parsed asynchronously with **Crawl4AI**, with **Camoufox** stealth fallback.
- **No bulk OSINT profiling** (Blackbird banned), **no breach/leak data** (Mosint used only as Gravatar/active-email verifier).
- **No raw port-25 SMTP probes** — Hunter.io API is the multi-signal verifier.

---

## Project structure

```
synergyscout/
├── backend/          FastAPI + PostgreSQL/pgvector + Celery
│   ├── app/
│   │   ├── core/         config, async database, logging
│   │   ├── models/       SQLAlchemy 2.0 (async) ORM models
│   │   ├── schemas/      Pydantic v2 schemas
│   │   ├── services/     jd_parser, xray, github_source, fetcher,
│   │   │                 normalizer, waterfall, scorer, pipeline
│   │   ├── api/v1/       jobs, candidates, sourcing, search endpoints
│   │   ├── tasks/        Celery app + durable sourcing task
│   │   └── utils/        LLM (OpenAI) wrappers
│   ├── alembic/          migrations
│   └── tests/            12 tests (fetcher, waterfall, parser, normalizer)
├── frontend/         Next.js 14 App Router + Tailwind + shadcn-style UI
│   ├── app/              dashboard (/), candidates (/candidates)
│   ├── components/       command palette, candidate drawer, sourcing terminal…
│   ├── lib/              api client (with offline mock fallback), types
│   └── stores/           Zustand (theme, drawer, palette, job selection)
└── docker-compose.yml    postgres+pgvector, redis, backend, worker
```

---

## Running the full stack

### 1. Infrastructure (PostgreSQL + pgvector, Redis)

```bash
docker compose up -d db redis
```

If you don't have Docker, install PostgreSQL locally with the pgvector extension
(`brew install pgvector`) and set `DATABASE_URL` in `backend/.env`.

### 2. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[scraping,dev]"

cp .env.example .env        # add your API keys (all optional for offline dev)

alembic upgrade head        # apply migrations
uvicorn app.main:app --reload   # http://localhost:8000
```

- Interactive API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

### 3. Frontend

```bash
cd frontend
npm install
npm run dev                 # http://localhost:3000
```

**Offline demo mode:** if the backend isn't running, the frontend automatically
falls back to realistic seeded mock data (8 candidates, 3 jobs), so the whole UI —
command palette, candidate drawer, live sourcing terminal — is demonstrable with zero
infrastructure. Set `NEXT_PUBLIC_API_URL` to point at a live backend.

### 4. Production worker (Celery)

```bash
cd backend
celery -A app.tasks.celery_app.celery worker --loglevel=info
```

---

## Environment variables (backend)

| Variable            | Purpose                                        | Required |
| ------------------- | ---------------------------------------------- | -------- |
| `DATABASE_URL`      | Async Postgres URL (+pgvector)                 | dev: yes |
| `REDIS_URL`         | Celery broker/backend                          | prod     |
| `EXA_API_KEY`       | LinkedIn profile fetch (stateless)             | sourcing |
| `SERPER_API_KEY`    | Boolean X-Ray search                           | sourcing |
| `HUNTER_API_KEY`    | Email pattern verification                     | contacts |
| `GITHUB_TOKEN`      | GitHub search API (higher rate limits)         | sourcing |
| `OPENAI_API_KEY`    | JD parsing, summaries, embeddings              | quality  |
| `OPENAI_BASE_URL`   | OpenAI-compatible endpoint (optional)          | optional |
| `OPENAI_CHAT_MODEL` | Chat model used for summaries/scoring (optional) | optional |
| `AUTH_PASSWORD_HASH` | Set by the app on first run; never edit by hand | auto |
| `AUTH_SESSION_TTL_SECONDS` | How long a sign-in lasts (default 14 days)  | optional |
| `AUTH_COOKIE_SECURE` | Set `true` when serving over HTTPS             | prod     |
| `AUTH_DISABLED`     | Skip the password, loopback only — dev only    | optional |
| `CORS_ORIGINS`      | Exact frontend origins; `*` is ignored         | yes      |

All keys optional — the pipeline degrades gracefully (heuristic parser, hashing
embeddings, mock-friendly responses). The LLM endpoint is OpenAI-compatible and
fully optional: leave `OPENAI_BASE_URL` empty to use `https://api.openai.com/v1`,
or point it at any provider you hold a key for — a local gateway (OmniRouter,
LiteLLM, Ollama, LM Studio) or a hosted one (Groq, SambaNova, Together,
OpenRouter, …). `OPENAI_API_KEY` is that provider's key. The same base URL and
model are configurable from the Settings page (AI / LLM provider).

---

## API surface

| Method | Path                                    | Description                        |
| ------ | --------------------------------------- | ---------------------------------- |
| GET    | `/health`                               | Liveness                           |
| GET    | `/api/v1/auth/status`                   | Whether a password is set / signed in |
| POST   | `/api/v1/auth/setup`                    | Set the password (first run, local only) |
| POST   | `/api/v1/auth/login`                    | Sign in, returns a session cookie  |
| POST   | `/api/v1/auth/logout`                   | Clear the session cookie           |
| POST   | `/api/v1/auth/change-password`          | Change it; signs out other devices |
| POST   | `/api/v1/jobs`                          | Create JD                          |
| GET    | `/api/v1/jobs`                          | List jobs                          |
| GET    | `/api/v1/jobs/{id}`                     | Job detail + pipeline status       |
| GET    | `/api/v1/jobs/{id}/candidates`          | Candidates for a job               |
| POST   | `/api/v1/sourcing/jobs/{id}/run`        | Kick off sourcing pipeline         |
| GET    | `/api/v1/sourcing/jobs/{id}/status`     | Live progress (polled by terminal) |
| GET    | `/api/v1/candidates`                    | List/filter candidates             |
| GET    | `/api/v1/candidates/{id}`               | Candidate detail (contacts, bio)   |
| PATCH  | `/api/v1/candidates/{id}`               | Shortlist / reject / note          |
| POST   | `/api/v1/search/semantic`               | pgvector semantic search           |

Everything under `/api/v1` except the `auth` routes requires a session cookie.
The first time you open the app it asks you to choose a password; that request is
only accepted from the machine running the backend, so an instance someone else
finds on the network cannot be claimed out from under you. There is no reset
link — if the password is lost, clear the `auth_password_hash` row from the
`app_settings` table (and `AUTH_PASSWORD_HASH` from `.env`) and the app becomes
claimable again.

---

## Verification

```bash
cd backend
pytest            # 12 passing tests
ruff check app tests

cd frontend
npm run build     # production build passes
```

## Roadmap

- **Phase 1 (done)** — Sourcing Engine & Talent Lake: X-Ray + GitHub sourcing,
  Exa/Crawl4AI/Camoufox fetch, waterfall contact resolution, pgvector scoring,
  Ashby-inspired UI.
- **Phase 2** — ATS/CRM: Kanban pipeline, interview scorecards, passwordless client
  portals ("Shortlists Explained"), automated email sequences.
- **Phase 3** — Predictive intelligence: retention alerts, conversational search,
  compensation & talent-density analytics.
