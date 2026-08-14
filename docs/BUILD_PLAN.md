# Synergy Scout — Build Plan

Repo: `mrnaveenksharma-dot/synergyscout-app`
Working branch: `hardening-and-sourcing-engine` (cut from `master`)
Reviewed: 2026-08-14. Backend ~7.1k lines Python, frontend ~3.4k lines TSX.

**Goal driving every decision:** get from a job description to a candidate
accepting an offer, with as few manual steps as possible.

Every claim in this document is grounded in a specific file and line of this
repository, verified by reading the code rather than inferred from
documentation. Where a claim came from executing the code, it says so.

---

## Progress

Updated as work lands. Each line names the commit so the code is findable.

- [x] **0.8 — test foundation + CI** (`1797d42`). Real PostgreSQL fixtures with
  per-test rollback, a leak canary proving isolation, `ruff check` clean (43
  findings → 0), and the repo's first GitHub Actions workflow: backend lint +
  tests against `pgvector/pgvector:pg16`, frontend `tsc --noEmit`.
- [x] **0.5 — pgvector extension in the migration.** `0001` now creates `vector`
  and `pg_trgm` before any table. Also fixed `alembic/env.py`, which ignored the
  caller's URL and always used `settings.database_url` — a migration aimed at
  another database silently hit the development one. Two tests run the real
  migration chain against an empty scratch database; verified they fail when the
  `CREATE EXTENSION` lines are removed.
- [ ] 0.1 — authentication on all API routes
- [ ] 0.2 — SSRF in key_tester
- [ ] 0.3 — SQL interpolation in `_pdl_search`
- [ ] 0.4 + B5 — candidate dedupe and URL canonicalisation
- [ ] 0.6 — transaction correctness in the pipeline
- [ ] 0.7 + B3 — waterfall dead code, fabricated confidence, empty-fetch rows
- [ ] E1 + E5 — 32-word query budget, generic-title crash
- [ ] E3 + E6 + E7 — query dedupe, unlisted cities, country markers
- [ ] A1 + B1 + B2 + B4 — snippet pre-scoring and a per-run budget
- [ ] A2–A5 — run every query, stop double-billing Exa, batch GitHub
- [ ] 1.1 / 1.2 + C — parallelism, shared clients, batching
- [ ] D — fit-scoring accuracy and tagged embeddings
- [ ] 2.1 + 2.4 — HNSW index and filter-before-limit
- [ ] 4.1 — search the internal pool before spending API calls
- [ ] 4.10a — seen-URL ledger, run records, stale-run reaper
- [ ] 3.1 + 3.2 — channel reality and real sending
- [ ] 3.3 + 3.4 — reply capture and the follow-up sequence
- [ ] 6.1 + 6.2 — Today dashboard and Outreach nav

---

## Explicitly out of scope

Parked at the user's request. Do not raise, do not implement, do not add to
any future plan unless the user reopens it:

- Deletion / retention controls and data-subject-rights machinery.
- The individual retention-risk-prediction caution.

---

## Phase 0 — Security & data integrity (build first)

Nothing else ships until these are done. The first three are the reason the app
cannot leave localhost today.

**0.1 Authentication on the whole API.**
`backend/app/api/v1/router.py` mounts eight routers with no auth dependency,
no middleware, no API key. Every endpoint is open, including `DELETE /jobs/{id}`
and `PUT /settings` (which writes API keys). Compose publishes `0.0.0.0:8000`.
Add a single auth dependency at the router level, plus rate limiting.
Single-user: one account, session cookie, no user table — but add nullable
`owner_id`/`actor_id` columns now so multi-user later isn't a backfill.

**0.2 Close the SSRF hole.**
`backend/app/services/key_tester.py:83-94` (`verify_model_connection`) takes a
caller-supplied `base_url` and POSTs to it, returning 200 bytes of the response
body to the caller. Unauthenticated. Same hole in `POST /settings/test-key`.
Fix: allowlist scheme, resolve DNS, reject private/loopback/link-local ranges.

**0.3 SQL string interpolation.**
`backend/app/services/providers.py:363` builds `job_title ILIKE '%{keywords}%'`
from JD-derived (possibly LLM-generated) text and sends it as PDL's `sql` param.
Switch to PDL's structured query API.

**0.4 Fix the duplicate-profile bug — actively corrupting data.**
`backend/app/services/pipeline.py:337-347`: with no `linkedin_url`, the upsert
matches on `full_name == X AND github_url IS NULL`, i.e. "any profile with this
name and no GitHub". Two different people with the same name merge into one
record. Fix: require a strong identity key (linkedin_url, github_url, or
verified email/phone); insert new when none exists; add a `dedupe_key` column
with a real unique constraint. Phone number (Phase 2) becomes a strong key here.

**0.5 Create the pgvector extension.**
`CREATE EXTENSION vector` appears nowhere in the repo. Migration `0001` fails on
a clean volume. Add to the top of `0001`, plus `pg_trgm` for fuzzy name search.

**0.6 Transaction correctness.**
- `pipeline.py:102-107` commits the FAILED state without rolling back first; if
  the error came from the DB the commit also throws and the job hangs in
  `SOURCING` forever. Add rollback, write failure state on a fresh session.
- `talent_pool.py:184` (`ensure_default_cards`) commits a session it doesn't
  own, mid-pipeline. Services take sessions; only the orchestrator commits.
- Add `heartbeat_at` + a reaper so restart-orphaned jobs can be re-run.
  Today `sourcing.py:28` returns 409 forever on a stuck job.

**0.7 Waterfall dead code + fabricated domains.**
- `waterfall.py:57` — the MOSINT branch is unreachable (step 1 already
  returned). Delete it or make step 1's failure fall through.
- `pipeline.py:32-40` — `_company_domain` guesses `companyname.com`. Every wrong
  guess burns a 100/month free-tier verifier call, and `accept_all` from a
  catch-all domain is treated as a hit (`waterfall.py:102`). Replace with real
  domain resolution + a company→domain cache.

**0.8 Add the missing test foundation.**
62 tests exist, all unit-level, none touch the database and none exercise
`Pipeline.run`. That's why 0.4 shipped. Add: a testcontainers Postgres+pgvector
fixture with per-test rollback; one end-to-end pipeline test with `respx`
stubbing all HTTP; contract tests pinning each vendor's response shape; a
migration up/down test. Add CI — there is no `.github/workflows` at all.

---

## Phase 1 — Performance & cost

**1.1 Process candidates in parallel.**
`pipeline._profile_candidates` (`pipeline.py:234`) is a serial `for` loop doing
~6 sequential HTTP round-trips per candidate (~9s each). 200 candidates = 30+
minutes. Restructure: bounded `asyncio.Semaphore` fan-out (start at 8) for the
pure fetch/enrich work, then persist serially on one session. Also parallelise
`xray.run_xray_queries` (`xray.py:69`).

**1.2 Gate expensive work on fit score.**
Today every discovered candidate gets the full contact waterfall + an LLM
summary + an embedding *before* anyone knows if they're relevant
(`pipeline.py:283-301`). `settings.fit_score_top_p = 25` exists in config and is
never read anywhere. Reorder: normalise → score (free, keyword) → embed top N →
resolve contacts for the shortlist only. ~8× fewer paid calls, same output.

**1.3 Cache everything content-keyed.**
Nothing is cached. Add Redis caching on `serp_search(query)`, on embeddings
keyed by `sha256(text)+model`, and a `resolution_attempts` table keyed by
`(email_or_pattern, provider)` with a TTL. Re-running a job currently pays full
price again.

**1.4 Rate limiting, retries, failure classification.**
`providers._get`/`_post` (`providers.py:178-199`) collapse every non-200 into
`None` — a 429, a 500 and a 404 are indistinguishable, so a rate-limited
provider is treated as dead instead of "retry in N seconds". Worse, quota is
only consumed on success (`providers.py:276, 296, 481, 586`), so the ledger
systematically undercounts and free tiers get blown. Add: `RateLimited(retry_after)`
/ `Transient` / `Permanent` / `QuotaExhausted` classification; exponential
backoff with jitter on transient only; consume quota on every attempt that
reached the vendor; a Redis token bucket per provider (makes 1.1 safe); a
circuit breaker that skips a provider after K consecutive failures.

**1.5 Move quota + usage state off the filesystem.**
`QuotaStore` (`providers.py:62-121`) and `UsageStore` (`usage.py:24`) do
unlocked full-file rewrites of JSON in `~/.synergyscout/`. Multiple processes
each hold their own copy — last write wins, so 4 workers can spend 4× a free
tier. Compose mounts no volume for it, so it also resets on every restart and
isn't shared between the `backend` and `worker` containers. Move to Redis
(`INCR` on a period-keyed counter).

**1.6 Actually wire up Celery.**
`app/tasks/sourcing.py:18` defines `sourcing_run` and **nothing ever calls
`.delay()`**. The only trigger path is FastAPI `BackgroundTasks`
(`sourcing.py:36`), so runs die with the web process and the `worker` container
receives nothing. When wiring it up:
- `asyncio.run()` per task against the module-global engine
  (`core/database.py:9`) will break — asyncpg connections bind to the loop that
  created them. Use a worker-specific engine with `NullPool`, or one long-lived
  loop per worker process.
- Add `task_acks_late`, `task_reject_on_worker_lost`, time limits,
  `result_expires`, `visibility_timeout`, `task_routes`, `retry_backoff`.
  Current `countdown=10, max_retries=2` retries the *whole* pipeline,
  re-spending every API call.
- Restructure as chain/chord: parse → one task per candidate → aggregate. Then
  one bad profile stops mattering and workers scale horizontally.
- Nothing runs `alembic upgrade head` in compose. Add a one-shot migration
  service that `backend` depends on.

**1.7 Size the connection pool.** `create_async_engine` uses defaults (5+10),
no `pool_recycle`. Set explicitly against Postgres `max_connections`; PgBouncer
before scaling workers.

**1.8 Observability.** No structured logging with correlation IDs, no metrics,
no tracing, no error tracking. When a run returns 3 candidates instead of 40,
nothing tells you which of nine providers degraded — every failure path is a
`logger.warning` and an empty list. Per-provider success rate, latency and yield
are how this system gets operated at all.

---

## Phase 2 — Search & retrieval quality

**2.1 Index the vector column.** `alembic/0001:50` creates `Vector(1536)` with
no index; `POST /search/semantic` (`search.py:29`) does an exact scan with a
1536-float distance per row. Add HNSW (not IVFFlat — your corpus grows
continuously with no retraining moment):
`USING hnsw (embedding vector_cosine_ops) WITH (m=16, ef_construction=64)`,
`hnsw.ef_search=100` per session.

**2.2 Stop mixing incompatible vectors in one column.**
`scorer.build_embedding_with_flag` (`scorer.py:34-45`) writes real 1536-d
OpenAI embeddings *and* MD5-hash bag-of-words vectors (384-d zero-padded to
1536) into the same column and the same index, with no record of which is which.
Every offline-mode profile is permanent noise in ANN results. Fit scoring already
guards on this (`scorer.py:88-94`); search does not. Add `embedding_model` +
`embedding_version` columns, a partial index excluding non-semantic rows, and a
re-embed backfill job.

**2.3 Fix the double dimension declaration.** Model reads
`Vector(settings.embedding_dim)` (`models/candidate.py:42`); migration hardcodes
1536. Changing `EMBEDDING_DIM` silently desyncs ORM from schema.

**2.4 Semantic search filters after limiting.** `search.py:30-33` limits in SQL
then filters `fit_score` in Python — ask for 25 above 80, get 3. Push into WHERE.

**2.5 Hybrid search.** No full-text infrastructure exists; `GET /candidates?search=`
uses `ILIKE '%term%'` on three columns (`candidates.py:36-40`), unindexable, plus
an identical second scan for the count. Recruiters need both exact-token
precision ("must have Kubernetes", "CISSP") and semantic recall ("scaled a
payments platform"). Build:
- A generated weighted `tsvector` column + GIN index; `gin_trgm_ops` on
  `full_name` for fuzzy names.
- **Reciprocal Rank Fusion** to combine keyword and vector ranks — cosine
  distance and `ts_rank_cd` are on incomparable scales and RRF needs no
  calibration.
- Cross-encoder rerank of the top ~50 for queries that matter. This is where
  recruitment precision actually comes from.

**2.6 Facet embeddings.** Currently one blob is embedded
(`name + headline + raw_bio`, `pipeline.py:291`). Split into a
`candidate_embeddings (candidate_id, facet, embedding)` child table — skills,
role/seniority trajectory, domain/industry. "Fintech payments backend lead" then
matches the domain facet instead of being diluted by a long bio. Highest-leverage
retrieval-quality change available.

**2.7 Batch the reclassify job.** `reclassify_pool` (`talent_pool.py:222`) loads
the entire candidate table into memory and runs 2 queries per profile in a loop,
inside a request handler. Will time out then OOM. Make it a batched Celery task
with keyset pagination.

---

## Phase 3 — Outreach engine (the biggest gap)

The pipeline currently stops at "draft a message". A field stores outreach
status and an endpoint writes a draft; nothing sends, nothing follows up,
nothing catches replies, and the offer stage is a label with no machinery.
This phase is what turns a research tool into a hiring tool.

### 3.1 Channel reality — this shapes everything

| Channel | Send | Reply capture |
|---|---|---|
| **LinkedIn** | Manual. Cannot be prefilled by anyone — the platform has no mechanism. Copy to clipboard + open thread; user pastes and sends. | Manual, or inferred from LinkedIn's own notification emails. |
| **Email** | Fully automatic. | Fully automatic — lands in the inbox the tool reads. |
| **WhatsApp** | Automatic, but first contact must use a pre-approved template; free-form only inside a 24h window that each inbound reply refreshes. | **Fully automatic** — arrives straight in the tool. |

**Strategy that follows from the table:** LinkedIn is the door-opener only. Once
the candidate shows interest, ask once for *both* mobile number and email —
never in the first message, which measurably lowers reply rates. From that point
every step is automated. WhatsApp becomes the working channel because replies
come back on their own; email carries the formal artifacts (details, offer).

### 3.2 Send flow

- Copy-to-clipboard + open-thread button for LinkedIn; true prefilled compose
  links for email and WhatsApp.
- **"I sent it" confirmation.** Because sends are manual, the tool cannot know
  whether it happened. Without this, follow-ups get scheduled from the *draft*
  time and the whole cadence drifts.
- Real email sending via the Gmail API (OAuth), with delivery tracking.
- WhatsApp Business template registration for first-contact and reminders —
  built behind a flag, credentials added later.

### 3.3 Reply capture

- **Paste-the-reply box.** Paste what they wrote; AI sets the status, extracts
  notice period / salary expectation / email / phone, and drafts the response.
  One paste instead of five form fields. This is the realistic floor for LinkedIn.
- **LinkedIn notification-email detection.** LinkedIn emails you when someone
  replies, often with the first line. Reading the inbox turns "did anyone reply?"
  into a notification. Imperfect (previews truncate, settings vary) but the
  closest thing to real automation on that channel.
- Automatic capture for email and WhatsApp.
- **No browser extension reading the LinkedIn inbox.** Technically possible;
  gets accounts restricted, and the whole design has deliberately stayed on the
  safe side of that line.

### 3.4 Follow-up sequence

Three follow-ups after the opener — that's where response rates flatten. Each
must say something *new*; "just following up" is the weakest message in
recruiting.

1. Opener.
2. +3 days — add specifics: salary range, team, stack.
3. +1 week — change angle to one question answerable in five words.
4. +2 weeks — polite close: "closing the loop, happy to reconnect another time."
   Reliably the highest-reply message of the four, because it removes pressure.

**Channel switch beats repetition:** if LinkedIn is silent after two attempts and
a verified email exists, move to email. This is where the contact-resolution
engine finally pays off.

**Stop rules matter more than the copy:** stop on any reply; stop permanently on
a no; never exceed three; and **never let two jobs chase the same person at
once** — that's the mistake that damages your reputation. Send on weekday
mornings in the candidate's timezone.

**Model:** `sequence` → `sequence_step (delay, template)` → `enrollment
(candidate, step, next_send_at, state)`. A Celery Beat tick claims due
enrollments with `SELECT ... FOR UPDATE SKIP LOCKED`. Suppression list checked
at *send* time, not enrollment time.

### 3.5 Phone number as a first-class field

The `phone` column exists and nothing ever fills it. Add it to the contact
waterfall, and ask for it in the interest-confirmation message. It unlocks:
two-way WhatsApp with automatic reply capture, interview reminders at T-1 day
and T-1 hour (the cheapest no-show fix there is), the option to just call, and
a far stronger identity key than name-matching for 0.4.

### 3.6 Booking + offer

- Booking link so interested candidates self-select an interview slot. Removes
  days of back-and-forth per candidate.
- Offer generation, approval, and acceptance tracking. The funnel currently ends
  at `HIRED` as a string with nothing behind it.

### 3.7 Response analytics

Log response rate per template, per step, per channel, per send time. After ~30
candidates you know your real numbers instead of guessing, and drafts improve
because they learn from what actually landed.

---

## Phase 4 — Sourcing engine enhancements

### 4.0 Efficiency audit — the engine is running at roughly a tenth of its capacity

Not "needs tuning". There are four separate multipliers being left on the table,
and they compound. What follows is what the code actually does, per candidate.

**Current cost of one discovered candidate** (`pipeline._profile_candidates`,
lines 222-317), all serial, all unconditional:

| Step | Call | Notes |
|---|---|---|
| Discovery | 1 SERP credit ÷ ~10 URLs | `xray_max_results: 10` |
| Profile fetch | 1 Exa `/contents` call | or a browser launch |
| GitHub extras | +1 REST call | `_enrich_github_profile`, one per user |
| Contact waterfall | 1-5 provider calls | runs for everyone, unscored |
| Summary | 1 LLM chat call | runs for everyone, unscored |
| Embedding | 1 embedding call | one text per request |
| Skill cards | 2 SQL SELECTs | `ensure_default_cards` re-runs per candidate |
| Progress | 1 COMMIT | per candidate |

Nothing in that column is conditional on the candidate being any good. The fit
score is computed at step 6 of 8 — after every paid call except the summary.

---

#### Group A — Yield: more people for the same money

**A1. `xray_max_results: 10` is throwing away 90% of every search credit.**
(`config.py:53`, passed as `num` at `xray.py:57`.) Serper bills per *request*,
not per result, and accepts up to 100 results in one. The same 5 credits that
currently return ~50 URLs would return ~500. This is the single cheapest change
in the entire plan: one integer. Pair it with the snippet pre-filter (B1) and the
per-run cap (B4) so the extra volume doesn't turn into extra fetch cost.

**A2. The LLM writes 8 queries; only 5 ever run.** `_SYSTEM_PROMPT`
(`jd_parser.py:251`) demands "exactly 8 precise Boolean X-Ray queries", and
`run_xray_queries` slices `queries[:limit]` with `linkedin_xray_queries: 5`
(`xray.py:69`). Three queries are paid for and discarded — and it takes the
*first* five, not the best five, because per-query yield is never recorded.
Run all 8, and log yield per query so 4.8's adaptive budget has data to work
with.

**A3. Every Exa-discovered LinkedIn profile is billed to Exa twice.** `_serp_exa`
already receives the profile text — it reads `item.get("text", "")[:300]`
(`providers.py:632`) and throws away everything past 300 characters. Then
`fetch_via_exa` (`fetcher.py:32`) makes a *second* Exa call to `/contents` for
that same URL. Exa's `/search` returns full contents in the same request. One
call, not two, for the entire LinkedIn discovery path.

**A4. The people providers get one vague query and a limit of 10.**
`pipeline.py:151` sends `" ".join(skills[:6])` — six skills mashed into one
keyword blob — with `people_max_results: 10`. Apollo's free tier is 100/day.
Query per skill group rather than per blob, and raise the limit.

**A5. GitHub costs one extra API call per user, serially.**
`_enrich_github_profile` (`pipeline.py:319`) calls `fetch_user` for each search
hit to get the name and bio. GitHub's GraphQL API returns 100 users in a single
request. 20 calls become 1.

---

#### Group B — Waste: stop paying for people you're about to discard

**B1. The free data that decides relevance is thrown away, then bought back.**
This is the biggest finding in the audit. Every SERP result already carries a
`title` and `snippet` (`providers.py:628-637`, `_serp_serper`, `_serp_bing`) —
and for a LinkedIn result those two fields contain the name, the headline, and
usually the location. That is enough to score fit approximately, for free.
`_profile_candidates` ignores `record["snippet"]` completely and goes straight to
the paid fetch for all 50 URLs.

Fix: score on title+snippet first, then fetch only the top N. On a typical run
where a third of results are worth a look, that removes ~65% of Exa fetches, LLM
summaries, embeddings and waterfall runs at once. This is the mechanism that makes
A1's 10× volume affordable — and it's what `fit_score_top_p: 25` was clearly
meant for before it was left unread (`config.py:55`).

**B2. The location filter runs after the money is spent.** `matches_location`
is applied at `pipeline.py:272` — after the profile fetch and normalisation. The
snippet usually states the location. Filter at discovery, not after enrichment.

**B3. Failed fetches become permanent junk rows.** If Exa has no key or returns
non-200, `fetch_via_exa` returns `{"content": ""}` (`fetcher.py:36, 48`). The
pipeline does not check. The normalizer then produces
`full_name = "Unknown Candidate"` (`normalizer.py:100`), and the run still pays
for a waterfall, a summary and an embedding on an empty string, then writes the
row and classifies it into skill cards. Every failed fetch permanently pollutes
the pool — and pollutes the vector index that 4.1 depends on. Guard: empty
content plus no structured record → skip, and log it as a fetch failure rather
than a candidate.

**B4. There is no ceiling on a run.** Whatever discovery returns gets the full
treatment. Add `max_candidates_per_run` and a per-run API-cost budget, checked in
the loop. Without this, A1 turns a £2 run into a £20 one.

**B5. The same person is bought several times over.** `_dedupe_records`
(`pipeline.py:211`) dedupes on the exact URL string. Real LinkedIn URLs arrive as
`/in/jane-doe`, `/in/jane-doe/`, `/in/jane-doe?originalSubdomain=in`, and with or
without `www.` — four strings, one person, four fetches, and with the
`linkedin_url` equality check in `_upsert_candidate` (`pipeline.py:338`), four
rows. Canonicalise (lowercase host, strip `www.`, strip query and trailing
slash) before dedupe, before the seen-URL ledger, and before upsert. This is the
same root cause as the Phase 0.4 bug and a prerequisite for 4.10's ledger.

---

#### Group C — Speed

**C1. A fresh TCP + TLS handshake for every single HTTP call.** Every network
function in the codebase opens its own client: `async with httpx.AsyncClient(...)`
in `fetch_via_exa` (`fetcher.py:44`), `github_source.search_users` (line 29),
`fetch_user` (line 42), and each `_serp_*` in `providers.py`. No connection
pooling, no HTTP/2 multiplexing, no keep-alive — roughly 100-200ms of pure
handshake per call, ~6 calls per candidate. Use one module-level client per host
family with `httpx.Limits`, created at startup. This is independent of 1.1's
parallelism and stacks with it.

**C2. A whole browser is launched per URL.** `fetch_via_crawl4ai`
(`fetcher.py:61`) constructs `AsyncWebCrawler` inside the per-candidate call, and
`fetch_via_camoufox_fallback` (line 75) launches an entire anti-detect browser
the same way. That's 1-3 seconds of process startup per non-LinkedIn candidate,
and with 1.1's concurrency it would mean 8 simultaneous browsers. Hoist to one
long-lived instance per run, with a page pool.

**C3. Embeddings go one text at a time.** `build_embedding_with_flag` calls
`embed_texts([text[:8000]])` — a single-element list (`scorer.py:123`). The
OpenAI embeddings endpoint accepts up to 2048 inputs per request, and
`embed_texts` already takes a list (`llm.py:99`). The batching is written and
unused. 200 candidates: 200 round trips → 1.

**C4. The JD embedding is recomputed on every run.** `pipeline.py:227` embeds
`skills_text` fresh each time. Store it on the job row; reuse it for 4.1's
internal search too.

**C5. 400 needless queries per run.** `talent_pool.classify_profile`
(`pipeline.py:309`) calls `ensure_default_cards` — a full `SELECT` of every skill
card — plus a second `SELECT` for existing links, once *per candidate*. Load the
cards once per run and pass them in.

---

#### Group D — Ranking accuracy: it finds people, then ranks them wrong

Yield and cost are fixable with tuning. This group is more serious, because the
fit score is what the entire product leans on — the shortlist, the outreach
priority, and eventually the Today queue.

**D1. Skill matching is bare substring containment.** `compute_fit_score`
(`scorer.py:69`) is `skill.lower() in candidate_text.lower()`. So `Go` matches
"Django", "Mongo", "Google", "algorithm". `R` matches every profile ever
written. `AI` matches "email", "maintain", "chain", "available". Scores are
inflated by an amount that varies unpredictably per candidate — which is worse
than being uniformly wrong, because it scrambles the ranking. Fix: word-boundary
regex, plus an alias map (`Golang`→`Go`, `JS`/`Node`→`JavaScript`, `k8s`→
`Kubernetes`, `postgres`→`PostgreSQL`).

**D2. Scores aren't comparable between jobs.** `hits / len(all_skills) * 100`
weights a must-have identically to a nice-to-have, and the denominator is however
many skills the LLM happened to extract. A JD with 30 skills makes every
candidate look weak; one with 4 makes everyone look strong. So a cross-job view
like "show me everyone above 70" is meaningless, and any threshold you pick is
really a per-job threshold in disguise. Fix: weight must-have vs nice-to-have
groups, and normalise so 70 means the same thing everywhere.

**D3. The score is computed over raw page chrome.** `candidate_text` is
`raw_bio` — the unmodified Exa markdown of the profile page. That includes
LinkedIn's "People also viewed" sidebar, recommended-jobs blocks, and other
people's headlines. A skill appearing in a *stranger's* headline in the sidebar
counts as a hit for this candidate. Meanwhile `parse_linkedin_markdown`
(`linkedin_profile.py`, 311 lines) already extracts a structured `skills` list
and `experience` array into `raw_data["linkedin"]` — the correct input, sitting
right there, unused by the scorer.

**D4. Seniority, years of experience and exclusions are parsed and then
ignored.** Grep across the whole backend: `years_experience` has zero uses
outside `jd_parser`; `seniority` appears only inside a prompt string in
`scorer.py:21`; `exclusions` is used for query negatives and nothing else. The
LLM extracts "8+ years, Principal level" and it influences neither scoring nor
filtering, so a two-year engineer whose profile dodged the negative keywords
ranks purely on skill words. `parse_linkedin_markdown` returns the experience
array needed to compute real tenure. Wire it in.

**D5. The truncation windows cut off exactly the part that matters.**
`raw_bio` is stored at 20,000 chars (`normalizer.py:131`), the summary sees the
first 6,000 (`scorer.py:102`), the embedding the first 8,000 (`scorer.py:123`).
On a LinkedIn markdown dump the first 6,000 characters are the header, the About
section and maybe the current role — the Skills section and earlier experience
fall outside the window. So the engine stores too much, uses too little, and uses
the wrong part. Feed the *structured* profile (skills, titles, companies, tenure)
to both the summary and the embedding instead of a prefix of raw markdown.

**D6. Real embeddings and MD5-hash embeddings are stored in the same column
with no way to tell them apart.** `build_embedding_with_flag` returns a
`semantic` boolean (`scorer.py:115-131`) and the pipeline uses it for the current
score, then discards it — `CandidateProfile` has `embedding` and no flag
(`candidate.py:42`). Any run without an OpenAI key writes MD5-hash vectors
(`_fallback_embedding`, `scorer.py:34`) padded to 1536 dimensions into the same
column as real ones. Later vector searches — including 4.1's internal-pool
search and 2.5's hybrid search — cannot exclude them and will return them as
neighbours. Add `embedding_model` and `embedding_is_semantic` columns, filter on
them in every vector query, and backfill when a key appears. This is the root
cause underneath 2.2.

---

#### Group E — The Boolean query builder

`jd_parser.py` is the best-written file in the repo — real recruiting knowledge:
city alias groups, title synonym swaps, an industry title map (Data Scientist →
Applied Scientist / Research Scientist), a two-tier location cascade, job-board
negatives. The *design* is right. The **execution has one fatal flaw that means
most of that knowledge never reaches Google at all.**

I ran the builder to see the actual output. Verbatim, query 1 of 8 for
"Senior Machine Learning Engineer, Bangalore, 8+ years":

```
site:linkedin.com/in/ (("Senior Machine Learning Engineer" OR "Senior ML Engineer"
OR "Senior AI Engineer" OR "Senior Artificial Intelligence Engineer" OR "Senior
Deep Learning Engineer") AND (LLM OR RAG OR LangChain OR Fine-tuning) AND (PyTorch
OR TensorFlow OR "Deep Learning" OR NLP) AND (AWS OR Docker OR Kubernetes) AND
(Python OR FastAPI OR PostgreSQL) AND (Bangalore OR Bengaluru OR "Greater
Bangaluru") -intern -student -fresher -trainee -intitle:"jobs" -inurl:"/jobs/"
-intitle:"hiring")
```

**66 words. Google's limit is 32.** Everything past word 32 is silently dropped.
The code *knows* this — three separate comments cite "Google's ~32-word budget"
(`jd_parser.py:180, 424, 549`) and cap title variants at 5 and skill groups at 4
for that reason. Nobody added the caps up. Here is the split:

| | |
|---|---|
| **Reaches Google (words 1-32)** | title OR-group, `(LLM OR RAG OR LangChain OR Fine-tuning)` |
| **Silently dropped (33-66)** | PyTorch/TensorFlow/NLP group, AWS/Docker/K8s group, Python/FastAPI/PostgreSQL group, **the entire Bangalore city group**, all four JD negatives, all three job-board negatives |

So the flagship "precision query" is really: *senior ML-ish title AND one of four
GenAI terms* — no location, no negatives, no tech stack. Every carefully built
bucket after position 32 is decoration. This explains any experience of results
that look geographically wrong or include job postings: the location filter and
the `-intitle:"jobs"` negative are both in the discarded tail.

Measured across all 8 Tier-1 queries: 66, 45, 46, 43, 43, 43, 22, 37 words.
**Seven of eight overflow.** Only query 7 fits. Tier-2 is worse — 58, 49, 50, 35
— because `_country_negatives` injects nine country negatives
(`jd_parser.py:412`), consuming ~11 of the 32 words before any real criteria.

**E1. Enforce a hard word budget at build time — the single highest-value change
in the whole plan.** Not a comment; a function that counts words and drops
buckets by priority until the query fits, in this order: `site:` → title group
→ location group → primary skill group → `-intitle:"jobs"` → one or two JD
negatives → secondary skill groups. Location and the job-board negative are worth
more than a fourth skill group and must never be the things that fall off. Add a
test asserting every generated query is ≤32 words — that one test would have
caught all of this.

**E2. Stop AND-ing four skill groups; that's a precision setting nobody asked
for.** `_skill_or_groups` (`jd_parser.py:565`) defaults to `max_groups=4`, and
`add(title_group, *or_groups, seniority)` (line 694) requires a match from *every*
group. A candidate must have a GenAI term AND a framework AND a cloud tool AND a
backend language, all present in the text Google indexed from their profile. On
LinkedIn — where the indexed text is often just headline plus About — almost
nobody satisfies four. It's academic today only because groups 2-4 get truncated
away; fix E1 without fixing this and yield *drops*. Two groups AND-ed is the
recruiter norm. Better: build one strict query and one loose one and compare
yield.

**E3. There are only 5 real queries, not 8.** Queries 2-5 are the identical title
group AND-ed with one skill group each; 6-8 drop the title. After truncation to
32 words, several become byte-identical strings — the same search paid for
repeatedly. Dedupe *after* truncation, not before.

**E4. Ask-verb variants are generated and never used.** Section 6 of the builder
(`jd_parser.py:703-709`) adds `"build" AND "machine learning"` style variants, but
the `cores` list already has 8+ entries by then and the Tier-1 loop breaks at 8
(`jd_parser.py:721`). Dead code in practice. Either drop it or reserve a slot.

**E5. A crash for common titles.** `ask_noun` (line 705) falls back to `singles`,
which is only assigned inside the `if not or_groups:` branch (line 682). With a
generic title like "Engineer" or "Developer" — every word stripped by
`GENERIC_ROLE_TERMS` — plus categorised skills present, `singles` is unbound and
the builder raises `UnboundLocalError`. Confirmed by running it. `Pipeline.run`
catches it (`pipeline.py:102`) and marks the job **FAILED with no candidates**,
so it reads as "sourcing broken" rather than a one-line bug.

**E6. Unlisted cities silently lose the Tier-2 safety net.**
`_location_strategy` (`jd_parser.py:372`) returns
`allow_no_location_fallback: False` for any city not in the 16-entry
`CITY_LOCATIONS` map — Ahmedabad, Jaipur, Coimbatore, Kochi, most of the world.
Verified. So there is no country context, no alias expansion, no Tier-2, and the
one Tier-1 query demands the literal city string. Fall back to country detection
so an unlisted city still gets a cascade.

**E7. Tier-2 negatives are self-defeating.** Nine `-"United States"` style
negatives to keep results local. But a Bangalore engineer who did a US master's,
or lists a US employer, or writes "distributed teams across the United States",
gets excluded. Negating other countries is a weak proxy for "in India" — use
positive country markers (`India` OR `Bengaluru` OR `Mumbai` …) instead, which
costs fewer words and excludes fewer real people.

**E8. Tier-2 only fires on a count, not on quality.** `pipeline.py:130` triggers
Tier-2 when Tier-1 returns fewer than `linkedin_min_target: 20` URLs. Twenty
irrelevant URLs suppress it; five excellent ones trigger it. Gate on *scored*
yield once B1's snippet scoring exists.

**E9. Exa gets the Boolean string stripped to keywords, then the same fallback.**
`_exa_keyword_query` (`providers.py:641`) strips operators for Exa's semantic
engine — correct, since Exa isn't Boolean. But that means Exa receives no
location and no negatives either, and it sits in the same priority chain as
Serper, so it is asked the same question in a degraded form. Give the semantic
provider a natural-language query built from the JD (that is what it is good at)
rather than a de-operatored Boolean string.

**Is the Boolean search worth it right now?** The design is worth keeping — don't
rewrite it. But as it runs today it is searching on a title and one skill group
with no location filter and no negatives, so it cannot be doing what it appears
to be doing. E1 and E5 are small, contained changes with a large effect. E2 is a
judgement call that needs a yield comparison, not a guess. This should be the
first sourcing work after Phase 0, ahead of everything in Groups A-D — no amount
of extra results per credit or better scoring helps if the query itself is
truncated before it reaches the search engine.

---

#### What this adds up to

Five multipliers, independent, so they stack: queries that actually carry their
criteria (E1) — the prerequisite for the rest meaning anything — ~10× more URLs
per search credit (A1), ~3× fewer paid enrichments per useful candidate (B1),
~10× fewer round trips (C1+C3), and a fit score that orders people correctly (D).
Group D decides whether the rest is worth having: a faster, cheaper engine that
ranks badly just reaches the wrong shortlist sooner.

Sequencing: E1 + E5 first, with the ≤32-word test. Then A1 + B1 + B4 as one
change (volume up, cost gated, ceiling on). B3 + B5 are small and belong with
Phase 0's data-integrity work.
Group C rides along with 1.1. Group D is its own piece of work and deserves a
scoring test suite — it is the one part of the engine where being wrong is
invisible.

---

### 4.1 Search the internal pool FIRST — currently it doesn't at all

**Confirmed by reading the code.** `Pipeline._discover_candidates`
(`pipeline.py:110-175`) opens straight into `xray.run_xray_queries(...)` — an
external SERP call. The only `select(CandidateProfile)` in the entire pipeline is
inside `_upsert_candidate` (`pipeline.py:336-347`), which runs *after* discovery,
enrichment and scoring, purely to decide insert-vs-update on one already-fetched
person. `talent_pool` is imported but used for exactly one thing: tagging a
profile with skill cards after the fact (`pipeline.py:309`). The stored
`embedding` column is never queried during sourcing — the only vector search in
the repo is the manual search endpoint (`api/v1/endpoints/search.py:29`).

So on every run, for a profile already sitting in the database with a complete
summary and embedding, the pipeline pays: 1 SERP query slot + 1 Exa profile fetch
+ 1 LLM summary + 1 embedding call + the contact waterfall — to arrive back at a
row it already had. The "Talent Lake" is write-only. It accumulates and is never
read from. That is the single largest waste in the system and it gets worse with
every job run, which is the exact opposite of how it should behave.

**Build — a Phase 0 stage in discovery, before any external call:**

1. Embed the parsed JD once (already computed for scoring).
2. Vector-search `candidate_profile` by cosine distance, with the same location
   and must-have filters discovery applies, filtered *before* the limit (the
   Phase 2.4 bug applies here too).
3. Score those internal hits with the existing `compute_fit_score_semantic` — no
   API cost, the embeddings are stored.
4. Attach qualifying internal matches to the job as `JobCandidate` rows with
   `source_channel = "INTERNAL_POOL"` and a `first_seen_run_id`.
5. **Subtract the internal yield from the external target.** Today
   `linkedin_min_target: 20` is measured purely on X-Ray yield. It should be a
   target for the *job*, not for the SERP: 12 good people found internally means
   asking the external providers for 8, not 20.
6. Refresh, don't re-source: an internal hit whose profile is older than N months
   goes to a cheap re-fetch queue (Phase 4.7) instead of a full rediscovery.

**Ordering inside discovery:** internal pool → LinkedIn X-Ray + people providers
→ GitHub/open-web fallback. Same cascade shape as the existing Tier-1/Tier-2
logic, one stage earlier.

**Two things to get right, or this backfires:**

- **Mark provenance clearly in the UI.** A candidate surfaced from the pool is
  not a fresh find, and the user needs to see that instantly — including whether
  they were already contacted for a *different* job (Phase 4.5). Silently mixing
  recycled and new profiles in one list destroys trust in the list.
- **Don't let the pool cannibalise the search.** If the internal stage satisfies
  the target every time, the pool stops growing and quality plateaus. Keep a
  floor of external queries per run regardless of internal yield — cheaper runs,
  but never zero discovery.

This is also what makes Phase 4.10's continuous sourcing affordable: with
internal-first plus the seen-URL ledger, run 2 onward costs a fraction of run 1.

**4.2 "Find more like this person."** Embeddings already exist; one click for 20
similar profiles is nearly free to build and is the most-used button in every
real sourcing tool.

**4.3 Network expansion.** From one strong GitHub candidate, reach collaborators,
followers, co-contributors. One good find becomes twenty.

**4.4 Timing signals.** Someone 18 months into a role is far more reachable than
someone who started last month. Tenure patterns, recent layoffs and open-source
activity tell you *who's ready to move*, not just who's qualified.

**4.5 Never resurface the same person twice.** Nothing tracks "already
contacted" or "rejected before" across jobs. Recruiters hate this more than
almost anything.

**4.6 Close the loop on channel effectiveness.** `source_channel` is stored but
never connected to who got hired. Wire it up and you learn which searches to run
more of.

**4.7 Refresh stale profiles.** A title captured eight months ago is wrong today.

**4.8 Adaptive query budget.** `jd_parser.py` is ~800 lines of genuinely good
recruiting knowledge (city aliases, title synonyms, industry title maps, tiered
geo fallback). Make it adaptive: log per-query yield and shortlist rate, then let
a bandit allocate the SERP budget across variants instead of the fixed
`linkedin_xray_queries: 5`. The existing Tier-1/Tier-2 cascade
(`pipeline.py:132-142`) is already the right shape; this generalises it.

**4.9 Replace the Bing HTML scraper.** `providers._serp_bing`
(`providers.py:656-708`) spoofs a Chrome User-Agent and regex-parses
`<li class="b_algo">` blocks. It is the **default path when no SERP key is
configured** (`providers.py:586-590`), so an out-of-the-box install scrapes a
search engine. It is also the most fragile code in the repo — a markup change
silently returns zero candidates with no way to distinguish "parser broke" from
"nobody matched". At minimum, alert on zero-yield discovery.

### 4.10 Continuous sourcing — what happens after run 1

**Today: nothing.** `POST /sourcing/jobs/{job_id}/run`
(`api/v1/endpoints/sourcing.py:18-37`) is the only trigger in the codebase.
`pipeline.py:99-101` sets `status="COMPLETE", progress=100` and the job stops
forever. There is no scheduler, no Celery Beat, no cron, no "watch this job"
concept — confirmed by grep across the whole backend. The user must click Run
again, and re-running today is actively harmful for four reasons:

1. **No memory of what was already seen.** Nothing records which URLs a prior
   run returned. A re-run re-issues identical X-Ray queries against the same
   index and pays full SERP + Exa + LLM cost to rediscover the same people.
2. **Pagination is never advanced.** Every SERP call passes a fixed `num`/`page`
   with no offset (`providers.py:621, 676, 732, 754`; `"page": 1` at line 305),
   so run 2 literally cannot reach result 11 onward. Re-running is guaranteed to
   return the same first page.
3. **It collides with the dedupe bug** (Phase 0.4) — the GitHub-only branch
   re-inserts duplicates rather than updating.
4. **A crashed run blocks re-entry.** `sourcing.py:28` returns 409 while status
   is `PARSING`/`SOURCING`. A process restart mid-run leaves the row stuck in
   `SOURCING` and the job can never be triggered again.

**Also missing: any signal that a run under-delivered.** `linkedin_min_target: 20`
gates whether fallback channels engage; a run that finds 3 people finishes as
`COMPLETE, progress=100` with no distinction from one that found 200.

**Build:**

- **Seen-URL ledger** — `sourcing_seen_url (job_id, url, first_seen_run_id,
  discovered_at)`, unique on `(job_id, url)`. Checked before enrichment, so a
  repeat discovery costs one index lookup instead of an Exa fetch, an LLM summary
  and an embedding. This is what makes re-running cheap, and it is a prerequisite
  for everything else here.
- **Run records** — `sourcing_run (id, job_id, trigger: MANUAL|SCHEDULED,
  started_at, finished_at, queries_issued, urls_seen, new_candidates,
  api_cost_estimate, status)`. There is a "Sourcing runs" nav item in the sidebar
  already with nothing real behind it.
- **Query cursors** — persist per-query-variant offset so successive runs page
  deeper instead of re-reading page 1.
- **Per-job watch toggle** — `job_description.sourcing_mode
  (ONESHOT|CONTINUOUS)`, `sourcing_cadence` (daily / every 3 days / weekly),
  `sourcing_paused_at`, plus a stop condition: pause automatically at N
  shortlisted or after M consecutive zero-yield runs, so an abandoned job doesn't
  quietly burn quota for weeks. Default new jobs to ONESHOT — opt in, not out.
- **Celery Beat** (needs Phase 1.6, which wires Celery up at all — `sourcing_run`
  in `tasks/sourcing.py` is currently dead code called from nowhere) with a
  single periodic sweep that claims due jobs via
  `SELECT ... FOR UPDATE SKIP LOCKED`. One sweep task, not one schedule entry per
  job, so jobs can be added and removed without touching the beat config.
- **Stale-run reaper** in the same sweep: any job in `SOURCING` with no progress
  update for >30 minutes is marked `FAILED` so it becomes runnable again. Fixes
  the 409 lock-out.
- **"New since you last looked"** — a diff view per job, and a
  `first_seen_run_id`-based badge. Without this, continuous sourcing produces a
  list that silently grows and the user has no idea what changed.
- **Under-delivery status** — distinguish `COMPLETE` from
  `COMPLETE_UNDER_TARGET` and surface it, so a thin run is visible rather than
  looking like success.
- **Feeds the Today queue** (Phase 6.1) — new candidates from an overnight run
  arrive as a "new to review" row. That is what turns scheduled sourcing from a
  background curiosity into the thing that makes the tool worth opening.

**Sequencing note:** the ledger, run records and stale-run reaper are worth
building early — they make manual re-runs safe and cheap on their own. The
scheduler itself should wait until Phase 3 outreach works, because a pipeline
that keeps finding people you have no reliable way to contact just grows a
backlog.

---

## Phase 5 — Productivity

- Bulk actions: select 20, move stage, enrol in a sequence. One-at-a-time today.
- One-keystroke shortlist/reject with a reason — which doubles as the training
  data for Phase 6 ranking.
- Side-by-side compare of 3–4 candidates.
- Saved searches, and a daily worklist: "here are your 20 to review today."
- Manual add by pasting a LinkedIn URL or a name. Recruiters always have
  candidates from outside the system.
- Notes and @mentions if anyone else ever uses this.

---

## Phase 6 — UI plan

### The core problem

The dashboard (`frontend/app/page.tsx`, 295 lines) is a **report, not a
worklist**. It shows four counters, a job-level "Needs attention" list, and a
table of all jobs. Every item links to a job page. Nothing on it tells you which
*person* needs something from you today — which is the one question a recruiter
opens the tool to answer. The user's instinct here is right and this is the
single biggest UI change.

Also worth knowing: `CONTINUE_HERE.md` describes a dashboard pipeline board,
context panel and candidate card in `components/dashboard/`. **Those files don't
exist** — only `metric-card.tsx` and `sparkline.tsx` do. The doc is stale;
that work was reverted or lost. Don't trust it as a description of the code.

### 6.1 Dashboard becomes "Today"

Rebuild around a single candidate-level action queue, above everything else:

- **Replies to capture** — you messaged them, a reply may be waiting. Highest
  priority, because a missed reply is a lost candidate.
- **Follow-ups due** — sequence step is due today, draft already written.
- **Ready to send** — shortlisted, contact resolved, never contacted.
- **Interviews today/tomorrow** — with a reminder-send action.
- **Went quiet** — three attempts done, no reply; decide to close or switch
  channel.

Each row: avatar, name, role/company, which job, why it's here, how many days
since last touch, and one primary action inline. Keyboard-driven: `j`/`k` to
move, `Enter` to act, `e` to open the drawer. Target: twenty candidates cleared
in under a minute, without leaving the page.

The four counters compress into a single thin strip at the top. The all-jobs
table moves below the queue or to `/jobs` entirely. Provider issues become a
small persistent banner rather than a section.

### 6.2 New nav section: Outreach

Current nav: Dashboard, Jobs, Talent pool, Sourcing runs, Reports, Settings —
there is nowhere for the thing we just spent this whole conversation on. Add
**Outreach**, containing the full queue (dashboard shows only the top slice),
sequence management, templates, and response-rate analytics.

### 6.3 Reply capture surface

A paste box that's always one keystroke away (`r` from anywhere). Paste →
AI-extracted fields shown for confirmation, not silently applied → status
updated, next step drafted. Show what the AI extracted and let it be corrected;
an opaque extraction that silently drops a salary expectation is worse than a
form.

### 6.4 Candidate drawer upgrade

`components/candidate-drawer.tsx` is already the largest component (539 lines).
Add:
- **Timeline** — every touch, view, stage change, message and reply in one
  column. This is what makes the tool feel like it remembers.
- **Contact block** with WhatsApp / call / email actions and per-field
  confidence + where it came from.
- **Provenance per profile field** — pairs with Phase 7's critic step; it's what
  makes a recruiter trust the record.

### 6.5 Make the live parts actually live

There is **no polling anywhere** in the frontend — I grepped for `setInterval`
and found none. The "live sourcing terminal" isn't live; there's a manual
Refresh button. Add SSE (or polling) on sourcing status so progress moves on its
own, and so the Today queue updates when a WhatsApp reply lands.

### 6.6 Command palette earns its place

`components/command-palette.tsx` runs with `shouldFilter={false}` and only
navigates. Make it search candidates and jobs, and run actions — "send to
Priya", "shortlist", "start sourcing". For a keyboard-first tool this is the
main interface, not a shortcut menu.

### 6.7 Consistency pass

Bulk-select affordance on every list; one density model; consistent empty and
loading states; the same keyboard grammar everywhere (`j`/`k`/`Enter`/`e`/`r`).

---

## Phase 7 — Advanced AI (later)

**7.1 Structured LLM output.** `chat_json` (`utils/llm.py:52-83`) relies on
`response_format` with a bare retry and a broad `except` returning `None`. The
JD parser can't distinguish "malformed response" from "no API key" — both
silently fall back to the heuristic parser (`jd_parser.py:775-797`). Use
tool-calling with a Pydantic schema (`ParsedJob` → `BaseModel`), retry once with
the validation error in the prompt, and record which path was taken.
Also: batch candidate summaries 10 per call, cap `raw_bio` at ~1500 chars (a
one-sentence summary doesn't need 6000), and set `max_tokens`.

**7.2 Self-correcting extraction.** The normaliser is regex and heuristics —
`normalizer._guess_name` takes "first line with 2-4 words and no digits" as the
name. Add an LLM critic that validates the normalised object against the raw
text and emits `{field: {value, confidence, evidence_span}}`. Low-confidence
fields get one re-extraction attempt with the critic's complaint; anything still
low goes to human review instead of being silently persisted.

**7.3 Learn from recruiter behaviour.** Log shortlist/reject pairs
(shown-but-rejected vs. shortlisted) **starting now**, before any model exists —
implicit feedback cannot be backfilled. This eventually replaces the fixed
`0.55 × keyword + 0.45 × cosine` blend (`scorer.py:94`) with a learned ranker.

**7.4 Measure contact accuracy honestly.** `_verify_and_score`
(`waterfall.py:106-127`) assigns 0.95 if a Gravatar exists and 0.80 otherwise;
`is_verified = confidence >= 0.9` (`pipeline.py:381`). A Gravatar proves someone
once registered that address on a blog — it is not deliverability evidence, and
its absence is not counter-evidence. Feed real bounce/reply outcomes into a
`contact_outcomes` table and set per-method confidence from observed precision.
Until then, "90% accuracy" is unfalsifiable.

**7.5 Conversational search.** Not text-to-SQL. A constrained tool-calling agent
over typed retrieval functions (`search_candidates(...)`,
`get_market_density(...)`, `compare_candidates(ids)`) where the LLM fills a
Pydantic argument schema and our code writes the SQL. Always render the filters
it chose so they can be corrected.

**7.6 Memory layers.** (a) entity — the deduped candidate record; (b)
interaction — every touch, view, stage change, reply, which powers "you spoke to
this person 8 months ago for a different role"; (c) recruiter-preference, from
7.3. (c) is the differentiator.

**7.7 Aggregate market density.** Candidates per skill per city from your own
pool plus SERP counts, as a nightly materialized view.

**7.8 ATS foundations.** Append-only `stage_transitions` table (`from`, `to`,
`actor`, `at`, `reason`) — funnel analytics and time-in-stage derive from it and
cannot be reconstructed later from a mutable `stage` column. Fractional indexing
(`position = (prev+next)/2`) plus optimistic concurrency on kanban cards.
Scorecards as per-competency ratings with evidence, never a single number.

**7.9 Refactor `providers.py`.** 770 lines coupling nine vendors, with per-vendor
`if/elif` chains in three separate dispatch functions. Adding a vendor means
editing five places. Extract to a registry of `Provider` classes.

---

## Suggested build order

1. **Phase 0** in full — security, then the dedupe bug, then the extension.
   Fold in **4.0/B3 + B5** (URL canonicalisation, drop empty-fetch rows) — same
   root cause as the dedupe bug, and both prevent pool pollution.
2. **4.0 Group E1 + E5** — enforce the 32-word budget with a priority-ordered
   drop list, fix the `UnboundLocalError` on generic titles, add the ≤32-word
   test. Do this before anything else in Phase 4: today most of the query is
   silently discarded by Google, so no other sourcing improvement can show its
   real effect. Then E3, E6, E7; E2 needs a yield comparison.
3. **4.0 Group A1 + B1 + B4 as one change** — raise results per search credit,
   score on the free snippet before paying to fetch, cap the run. Biggest
   cost/yield swing in the plan and it is mostly deletion of premature work.
4. **1.1 + 1.2 + 4.0 Group C** — parallelism, fit-score gating, shared HTTP
   clients, batched embeddings, hoisted browser. All the same edit surface.
5. **4.0 Group D** — fix the fit score, with a scoring test suite. Do this before
   anything that consumes the score (shortlists, outreach priority, Today queue),
   or you build on a ranking you can't trust. D6 also unblocks 2.2.
6. **2.1 + 2.4** — vector index and the search filter bug. Prerequisites for 4.1,
   since internal-first search *is* a filtered vector query.
7. **4.1** — internal-pool-first discovery. Cuts the cost of every run from here
   on and compounds; do it before adding more ways to run the pipeline.
8. **4.10 (partial)** — seen-URL ledger, run records, stale-run reaper. Makes
   re-running a job cheap and safe; unblocks the scheduler later.
9. **3.1–3.4** — send flow, reply capture, follow-up sequence. This is the
   product.
10. **6.1 + 6.2** — the Today queue and the Outreach section, so Phase 3 has
    somewhere to live.
11. **4.2 + 4.5** — find-similar, and never resurface the same person twice.
12. **4.10 (rest)** — Celery Beat, watch toggle, cadence, diff view.
13. Then Phase 5, the rest of Phase 2, Phase 6, Phase 7.

Each item is independently useful, so nothing sits half-finished.

## Decisions (confirmed 2026-08-14)

**Mail provider: Google.** Use the Gmail API via OAuth (not SMTP/IMAP) — one
consent flow covers both sending and reading, and reading is what makes
automatic reply capture and LinkedIn notification detection work. Needs a Google
Cloud project with the Gmail API enabled and OAuth credentials; the `gmail.send`
+ `gmail.readonly` scopes are restricted, so a single-user setup should stay in
"testing" mode with the user's own account as the sole test user — that avoids
Google's verification review entirely. Store refresh tokens encrypted. Use Gmail
push notifications (Pub/Sub watch) rather than polling for new mail.

**WhatsApp: build it, configure later.** Access is obtainable but not yet in
place. Build the channel behind a feature flag that is *on* in the UI, with
credentials empty — same degrade-gracefully pattern the codebase already uses for
API keys (`config.py`, `providers.py`). Everything works the moment credentials
land. Start template approval early; it takes time and gates first-contact
messages.

**Single-user now, multi-user later.** Auth in 0.1 = single account, session
cookie, no user table. But: add a nullable `owner_id` / `actor_id` to
`job_descriptions`, `job_candidates`, the outreach tables and
`stage_transitions` from the start. Nullable columns cost nothing now and save a
painful backfill later. Skip notes/@mentions (Phase 5) until multi-user is real.

**Work in the real project directory:**
`/Users/naveen/Documents/Business Development Tool/synergyscout`.
Verified identical to `origin/master` — same commit `e2b40ab`, clean working
tree, nothing uncommitted. The `/tmp/ss-review` clone was read-only for this
review; delete it.

**Git hygiene — do first.** The repo has exactly one commit ("Initial commit")
and the local branch is `master` while GitHub's default is `main`. With a single
commit there is nothing to revert to, and Phase 0 changes security code and the
database schema. Before any code changes: create a branch, commit in small
reviewable steps, and reconcile the `master`/`main` mismatch.
