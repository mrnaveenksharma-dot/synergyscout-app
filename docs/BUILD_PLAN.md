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
- [x] **0.1 — authentication on all API routes** (`825d1dd`). One `require_auth`
  dependency on a wrapper router, so a newly mounted endpoint file is protected
  without anyone remembering a decorator. scrypt password, HMAC-signed cookie
  keyed off the password hash (so a password change logs out every other
  device), per-IP sliding-window rate limits with a tighter bucket on login,
  loopback-only first-run claim, a write allowlist on `PUT /settings` so it can
  no longer reach `auth_password_hash`, no wildcard origin with credentialed
  CORS, Compose bound to `127.0.0.1`. Frontend gets a sign-in wall and stops
  hiding 401s behind demo data. 66 tests including an OpenAPI-driven sweep over
  every mounted operation.
- [x] **Step 1 — pyright type checking works.** `pyright` (1.1.408, installed
  globally via npm) now runs clean on `backend/` with `typeCheckingMode = "basic"`
  configured in `backend/pyproject.toml`. 22 findings fixed, of which two were
  real bugs, not annotation noise: `_progress_commits` was declared
  `dict[int, int]` but keyed by a uuid string, and `JobCandidate.__table__.delete()`
  leaned on an attribute the typed `FromClause` does not expose. SQLAlchemy
  relationship annotations use `TYPE_CHECKING` imports.
- [x] **Step 2 — Hunter.io wired properly, Resend key slot added.** Two real
  defects fixed. (a) The company *domain* was guessed by lowercasing the company
  name and appending `.com`, which is right for "Razorpay" and wrong for most
  Indian employers ("Tata Consultancy Services" → `tataconsultancyservices.com`,
  not `tcs.com`); every downstream guess inherited the error and each wrong guess
  spent a verification credit to disprove. New `app/services/hunter.py` resolves
  the real domain through `/v2/domain-search` first, keeping the old guess as a
  last resort. (b) `_guess_and_verify_hunter` never called Hunter's email finder
  despite its name — it guessed `first.last@domain` and ran the generic verifier
  chain. `/v2/email-finder` now runs first, since Hunter already knows each
  company's address pattern, with the guess retained behind it. Hunter's
  "searches" allowance is metered separately from its "verifications" allowance,
  so a new `FIND` provider kind and `hunter_find` spec keep discovery from
  quietly eating the verification budget; a company→domain cache (negatives
  included) stops a 25-a-month allowance evaporating on repeat employers. The
  unreachable `MOSINT` branch of `execute_waterfall` was deleted (part of 0.7).
  Resend got a config slot, a settings-allowlist entry, a connection checker that
  reports domain verification rather than just key validity, and Settings UI:
  a key field plus "Send from" and "Replies go to". No sending code yet — that is
  3.1 / 3.2. 148 tests, ruff clean, pyright clean, frontend `tsc` clean.
- [ ] Step 3 — test against the real Hunter and Resend keys (needs the user's keys)
- [x] **0.2 — SSRF in the key-tester probes.** `verify_model_connection` and
  `POST /settings/test-key` fetch a `base_url` the caller supplies, and the
  failure path echoed `resp.text[:200]` back — so the "Test connection" button
  could be aimed at any address the server could reach and would hand back what
  it saw, including `169.254.169.254` (cloud instance metadata) and the ECS
  credential endpoint. A blanket private-address block was not an option:
  pointing the app at a local LLM (Ollama, LM Studio, LiteLLM) *is* the feature,
  and those listen on loopback. New `app/core/net.py` draws the line at what is
  never a language model instead — non-http(s) schemes, embedded credentials,
  link-local/metadata, multicast, reserved, and unspecified addresses — while
  loopback and LAN stay reachable behind `key_tester_allow_private_endpoints`
  (default true; a hosted deployment sets it false and gets public endpoints
  only). Three supporting controls close the rest: *every* address a hostname
  resolves to is checked, not just the first, so a dual-homed name cannot sneak
  through; redirects are no longer followed, so an allowed host cannot bounce the
  request to a refused one; and the response body is never echoed, which
  downgrades any residual hole from readable to blind. Ordering inside
  `_classify` is load-bearing and caught by test: Python considers IPv6 `::1`
  reserved (it sits in `::/8`), so loopback must return before the reserved
  check, and the `ipv4_mapped` unwrap must come above both or
  `::ffff:169.254.169.254` slips past. 34 new tests (29 in `tests/test_net.py`,
  5 SSRF cases in `tests/test_key_tester.py`) pin both halves — local endpoints
  keep working, never-legitimate targets are refused. 182 tests, ruff clean,
  pyright clean. **Left open deliberately:** DNS rebinding. The check resolves,
  then httpx resolves again at connect time, so a TTL-0 record could differ
  between the two. Closing it means pinning the resolved IP into the connection,
  which is a larger change than a single-user localhost app warrants.
- [x] **0.3 — SQL string interpolation in the PDL search.** `_pdl_search` built
  `job_title ILIKE '%{keywords}%'` from LLM-written, job-description-derived text
  and posted it as PDL's `sql` parameter — that SQL runs against PDL's entire
  person index, not ours, so an apostrophe in a skill name broke the query and
  anything more deliberate rewrote it. Replaced with PDL's structured
  Elasticsearch query (`_pdl_query`), which carries the keywords as data. The
  rewrite also fixed a silent relevance bug that was arguably costing more:
  `pipeline.py` passes six skills joined by spaces, and `ILIKE '%python django
  postgres react aws docker%'` demanded that exact phrase as a literal substring
  of the job title, which no real title contains — every call spent a credit to
  match almost nothing. Now `match` with `operator: or` and
  `minimum_should_match: 50%`, and the location is a `multi_match` across
  `location_name` / `location_locality` / `location_country` because free text
  like "Bangalore, India" could be any of them. 7 new tests. 189 tests, ruff
  clean, pyright clean.
- [x] **0.4 + B5 — candidate dedupe and URL canonicalisation.** Done together
  because they are one bug at two layers, as the plan predicted. The same LinkedIn
  profile arrives from the search engines as at least eight different strings
  (`/in/jane-doe`, with a trailing slash, with `www.`, with
  `?originalSubdomain=in`, over http, mixed case, with a `#experience` fragment,
  bare with no scheme). `_dedupe_records` compared raw strings, so those were
  eight people: eight profile fetches, eight enrichment waterfalls, eight verifier
  credits, eight rows. And when a candidate had no LinkedIn URL at all, the upsert
  matched on `full_name == X AND github_url IS NULL` — "any profile with this name
  and no GitHub" — so two different people called Rahul Sharma merged into one
  record, each overwriting the other's bio.
  New `app/core/urls.py` is the single source of truth: `canonical_url` (one string
  per profile), `linkedin_slug`, `github_username` (which rejects repository URLs —
  `github.com/jane/project` is not an identity, or every contributor to a repo
  merges into one row), and `dedupe_keys` / `dedupe_key`. Canonicalisation is
  applied at all three entry points, because one un-canonicalised path reintroduces
  the duplicate downstream: `xray.run_xray_queries` (cheapest place to collapse, before
  any fetch), `Pipeline._dedupe_records` (before enrichment), and
  `normalizer.normalize_candidate` (before storage).
  Identity is now an explicit `dedupe_key` column with a real unique index —
  `li:<slug>` beats `gh:<username>` beats `em:<address>`, and a name is never a key.
  Lookup walks *every* key rather than just the strongest: someone stored last week
  as `gh:rahuls` who turns up today with a LinkedIn URL has strongest key
  `li:rahul-sharma`, which matches nothing, so keying on it alone inserted a second
  row for someone already in the pool. A match promotes the row to the strongest
  key, which is safe against the unique constraint precisely because the walk
  already proved every stronger key is unoccupied.
  **The deliberate failure mode:** a candidate with no strong key gets a *new* row
  rather than being matched on name. A spurious duplicate is cosmetic and the user
  can merge it; two people fused into one record loses data silently. This relies
  on PostgreSQL treating NULLs as distinct in a unique index, which is what lets
  unlimited keyless rows coexist — pinned by a test so it cannot regress into a
  constraint violation.
  Migration `0007` adds the column, canonicalises existing `linkedin_url` /
  `github_url` in pure SQL (no application import, so the chain does not depend on
  app code being importable at that revision), backfills with
  `DISTINCT ON (key) ORDER BY key, created_at ASC` so the oldest row keeps the key
  and newer duplicates are left NULL rather than deleted — deleting would cascade
  to their contacts and job links — then creates the unique index.
  It also **drops the UNIQUE constraint on `linkedin_url`** (from `0001`, also
  removed from the model). That was never really an identity constraint: two shapes
  of one profile URL both satisfied it. After canonicalisation they collapse onto
  one string, so it would have fired on exactly the historical duplicates this
  migration exists to find. The downgrade does not restore it, because
  canonicalisation is not reversible and re-adding it would fail on the very
  databases that needed the fix.
  38 new tests: 23 in `tests/test_urls.py` (anchored on the eight observed URL
  shapes collapsing to one), 14 in `tests/test_candidate_dedupe.py` (9 DB-backed,
  including "same name, no identity, stays two people with both bios intact"), and
  a migration test that seeds a bare database at `0006` with real messy duplicates
  and asserts the backfill picks one winner — the only way to catch a failure that
  exists solely on an already-populated database. 227 tests, ruff clean, pyright
  clean.
- [x] **0.6 — transaction correctness in the pipeline.** Three separate faults, all
  of which left the app lying to the user about what was happening.
  *The failure that could not be reported.* The old handler set `FAILED` on the live
  session and committed. That only works when the error came from somewhere other
  than the database; when the error *was* a database error the session was already
  in a failed transaction, so the commit raised too, the exception escaped the
  handler, and the job sat in `SOURCING` forever — which the trigger endpoint then
  answered with a 409 on every retry. The single failure most worth reporting was
  the only one that could not be. `Pipeline._record_failure` now rolls back first,
  falls back to a brand-new `SessionLocal()` if the session still refuses, and never
  propagates.
  *Services committing sessions they do not own.* `ensure_default_cards` committed
  from inside `classify_profile`, i.e. from the middle of the pipeline's
  per-candidate work, making everything written so far permanent at an arbitrary
  point and defeating the rollback above. It now flushes; `list_cards`, which owns
  its session, commits instead. Two tests pin the discipline by writing a marker
  row, calling the service, rolling back and asserting no survivors.
  *Runs stuck forever.* `status` alone cannot tell a dead run from a slow one, so a
  killed process, a slept laptop or a restarted container left a job permanently
  unstartable. New `heartbeat_at` column (migration `0008`, with a partial index
  covering only the running states) stamped on every progress update; new
  `app/services/job_state.py` with `is_running` / `is_stale` / `reap_stale_jobs`;
  the reaper runs on app startup so the dashboard, runs list and job page stop
  showing work that stopped hours ago. Staleness threshold is 10 minutes — the
  slowest legitimate gap between heartbeats is one candidate's fetch-and-enrich
  cycle, several HTTP calls at 25s timeouts each. A NULL heartbeat on a running job
  counts as stale (covers rows predating `0008`, and a run that died before its
  first heartbeat), but the trigger endpoint stamps the heartbeat immediately so a
  second click cannot start a duplicate run through that window. The 409 is now
  conditional: a live run is refused, a stale one restarts.
  The status endpoint returns `stalled`, and the frontend acts on it — the sourcing
  terminal stops polling, stops the spinner, and says in plain words that the run
  stopped and pressing Run sourcing again is the fix, instead of spinning on a dead
  run forever.
  20 new tests in `tests/test_job_state.py`, including a run that fails from a real
  database error (`SELECT 1 / 0`) and still records `FAILED`, a poisoned session
  that forces the fresh-connection path, a 4-minute-quiet run that must *not* be
  reaped, and a stuck run that can be restarted. 247 tests, ruff clean, pyright
  clean, `tsc --noEmit` clean.
- [x] **0.7 + B3 — fabricated confidence, and rows built from failed fetches.**
  Two faults, and the second one was writing permanent garbage into the pool.
  *Confidence numbers that were inventions.* Every number this app shows as a
  percentage comes from the waterfall, and anything at or above 0.9 sets
  `is_verified` on the stored contact — which the dashboard counts as a "verified
  contact" and outreach will trust when it decides whether to send. Three of those
  numbers were fiction. A Gravatar hit scored **0.95**, above the verified line, on
  evidence that only says somebody once registered that address with a third-party
  avatar service, possibly years ago; it says nothing about whether mail sent there
  arrives today. A guess on a **catch-all** domain — a domain that accepts mail
  addressed to anything, so of course it accepted the guess — was scored
  identically to a mailbox a verifier had actually confirmed, meaning every
  employee of every catch-all domain was reported as a confident verified contact
  and outreach to most of those addresses would go nowhere. And Hunter's *pattern*
  score, which describes how the company writes addresses rather than whether this
  person has a mailbox there, could reach 0.85. Fixed by naming every confidence
  level next to the evidence that earns it (`CONF_VERIFIED_DELIVERABLE`,
  `CONF_SELF_PUBLISHED`, `CONF_COMMIT_HEADER`, `CONF_CATCH_ALL`, `CONF_UNCHECKED`,
  `GRAVATAR_BONUS`) with a single `VERIFIED_THRESHOLD` beside them; capping every
  unverified path below that line; threading the verifier's actual answer out of
  `_guess_and_verify_hunter` as `(email, status)` so `valid` and `accept_all` stop
  being the same result at the one point where the difference is known; and
  returning explicit `verified` and `evidence` fields that `_upsert_contact` now
  stores rather than re-deriving the decision from the number and letting the two
  disagree.
  *Rows built from failed fetches (B3).* Every fetcher path reported failure as
  `{"content": ""}`, which is indistinguishable from a successful fetch of a page
  that was genuinely blank — and the pipeline did not check either. So a dead
  profile URL cost a contact waterfall (paid verifier credits), an LLM summary and
  an embedding, all computed on an empty string, and was then written into the pool
  as a candidate named "Unknown Candidate" with no identity key — so it could never
  match itself again and every run added another one — and classified into skill
  cards and into the vector index that the internal-pool search (4.1) is going to
  read from. Fixed with an explicit `ok` flag on every return from `fetcher.py`,
  two skip guards in the profiling loop (a failed fetch; a fetch that produced no
  usable identity), a `_has_identity` check that rejects the normalizer's
  last-resort "Unknown Candidate" while keeping a keyed profile whose owner simply
  has no display name set, a failure counter and a run-level log line so a thin run
  reads as "18 candidates, 4 fetches failed" instead of silently reporting as
  complete. Progress still advances across skipped candidates, so a run where every
  fetch fails finishes the bar instead of freezing at 35% and looking hung.
  Also fixed en route: an uncaught `httpx.HTTPError` in `fetch_via_exa` that would
  abort an entire run partway through and lose every candidate still queued behind
  it; non-JSON bodies from Exa and from the GitHub events API (both answer 200 with
  an HTML page when rate limiting); and a real frontend bug — `HUNTER_FINDER` was
  missing from `Contact["source_method"]`, so the badge and label lookups rendered
  blank for exactly the highest-quality contacts the app produces.
  29 new tests: 6 in `tests/test_fetcher.py` covering each failure shape,
  11 in `tests/test_waterfall.py` pinning each kind of evidence to its number
  (including "a Gravatar alone cannot reach the verified bar" and "a catch-all
  guess is not a verified contact"), and 12 in a new `tests/test_pipeline_guards.py`
  asserting that a failed fetch writes no row and never spends a contact credit,
  while a real person found between two failures still lands. 276 tests, ruff clean,
  pyright clean, `tsc --noEmit` clean.
- [x] **E1 + E5 — the 32-word query budget, and a crash on generic titles.**
  Google reads about the first 32 words of a query and silently discards the
  rest. No error comes back; the search simply answers a narrower question than
  the one we asked. The flagship "precision query" this app was sending was **66
  words**, so everything past word 32 — the entire Bangalore location bucket, all
  four JD negatives, all three job-board negatives and three of the four skill
  groups — never reached the search engine. What was actually being searched was
  *a senior ML-ish job title AND one of four GenAI terms*, with no location filter
  and nothing keeping job adverts out of the results. Measured across the eight
  Tier-1 queries: 66, 45, 46, 43, 43, 43, 22, 37 words — seven of eight
  overflowed. Tier-2 was worse (58, 49, 50, 35) because nine country negatives
  spent ~11 words before a single real criterion. Three separate comments in the
  file cited the budget, and caps were chosen because of it, but nobody ever added
  the caps up.
  Fixed by making the budget something the code enforces rather than something it
  mentions. Each query is now assembled as a list of ranked buckets and passed
  through `_fit_to_budget`, which counts words and drops whole buckets — worst
  rank first — until the query fits. Whole buckets, because half a bucket is worse
  than none: an OR-group with two of its four skills removed quietly changes what
  the query requires, whereas a dropped group is a trade we chose. The ranking
  encodes that choice: **location and `-intitle:"jobs"` outrank a fourth skill
  group and never fall off**, seniority outranks the JD exclusions (one word doing
  the work of `-intern -student -fresher` together), and Tier-2's country
  negatives go first of all. The title group is the one bucket that is narrowed
  instead of dropped — its five variants are all names for the same role, so
  keeping the two closest phrasings costs far less than losing the primary skill
  group, and dropping it outright would leave a query byte-identical to the
  deliberately title-less one further down the matrix. The budget also reserves a
  word for the `site:linkedin.com/in/` operator that `xray_search` prepends, so a
  query that fits here still fits once it is actually sent. Dedupe now runs on the
  fitted string, so two queries that collapse to the same search after trimming
  are no longer paid for twice (half of E3, arrived at for free).
  *The crash (E5).* `ask_noun` fell back to `singles`, a variable assigned only
  inside the `if not or_groups:` branch. A generic title — "Engineer",
  "Developer", "Analyst": every word stripped as a generic role term — together
  with categorised skills present meant that branch was skipped, `singles` was
  unbound, and the builder raised `UnboundLocalError`. `Pipeline.run` caught it
  and marked the job **FAILED with no candidates**, so a one-line bug presented as
  "sourcing is broken". `singles` is now bound unconditionally, and when a title
  has no distinctive noun left the ask variants stand on the strongest single
  skill rather than emitting a bare `"build"` that would match the whole web.
  Also fixed en route: `_title_variants("Engineer")` returned
  `["Engineer", " Engineer"]` — the same word twice, differing by a leading space,
  so the tightest budget in the module was paying three words to render
  `(Engineer OR Engineer)`; a single title variant no longer gets parentheses at
  all. And the LLM path bypassed the builder entirely, using the model's own
  `boolean_queries` verbatim — the model does not count words either, so
  configuring an API key would have reintroduced exactly this truncation.
  LLM-supplied queries now go through `fit_external_query` (a parenthesis-aware
  splitter, then the same budget), are deduped after fitting, and the builder
  still runs so the Tier-2 cascade exists on that path too, which it previously
  did not.
  31 new tests in `tests/test_query_budget.py`, led by the one assertion that
  would have caught all of this — every generated query is within the budget,
  across nine title shapes that each expand through a different branch — plus
  tests pinning the trade-offs (location survives, the job-board negative
  survives, the fourth skill group is what goes), the generic-title crash for four
  titles, and the LLM path. Same JD, after: 31, 30, 31, 30, 30, 30, 17, 31 words.
  307 tests, ruff clean, pyright clean, `tsc --noEmit` clean.
- [x] **E3 + E6 + E7 (with E4) — unlisted cities, positive country markers, and eight slots holding eight real searches.**

  Three findings that turned out to be one story: the search was quietly asking a
  narrower question than we thought, and excluding real candidates while doing it.

  **E6 — an unlisted city lost its whole safety net.** `_location_strategy` knew
  16 cities. Every other place on earth — Ahmedabad, Jaipur, Coimbatore, Kochi,
  Indore, Nagpur — came back with `country_context: None` and
  `allow_no_location_fallback: False`. That meant no Tier-2 cascade existed at
  all, and the one Tier-1 query demanded the literal city string appear on the
  profile. A Kochi engineer whose LinkedIn location reads "Kerala, India" was
  invisible, and nothing in the run said so — the job just came back short.

  Fixed with `CITY_COUNTRY_HINTS`, a ~130-entry city→country map (heavy India
  coverage, plus US/UK/EU/Gulf/APAC/LatAm/Africa). These cities need no alias
  expansion; they only need to know where they are. Matching is longest-key-first
  and word-bounded, so "Navi Mumbai" is not resolved by "Mumbai", "Greater
  Noida" is not resolved by "Noida", and "Goalpara" is not resolved by "Goa".
  Listed cities still match first, so "Bangalore" keeps bringing "Bengaluru"
  with it. `_location_strategy` now has four cases in order of how much it
  knows: listed city (aliases + country), hinted city (own name + country), bare
  country name (country only — and it now keeps its fallback, since there is no
  city to drop), and genuinely unknown (literal string, no fallback).
  `_heuristic_parse` consults the hint map too, so a JD naming only Coimbatore
  no longer parses with no location at all.

  Found while testing: a headline like `Senior ML Engineer — Ahmedabad, Gujarat`
  put the city *inside the title*, because the em dash was not in the
  clause-separator list. The city then reached Google as a quoted phrase no
  profile contains, costing ~5 words of the tightest budget in the module, on
  every single query. Em dash, pipe and interpunct added.

  **E7 — the Tier-2 negatives excluded the people we wanted.** Tier-2 dropped
  the city and instead negated nine other countries to "keep results local". But
  `-"United States"` fires on a Bangalore engineer who did a US master's, lists a
  US employer, or writes "distributed teams across the United States" — none of
  which is evidence about where they live. It also spent ~11 words of a 32-word
  budget to do it, and ranked last in the drop order, so half the time the
  budget threw the location signal away entirely. Replaced with
  `_country_positive_group`: one bucket, ≤4 markers, `(India OR Bengaluru OR
  Bangalore OR Mumbai)`. Same question, asked directly, in fewer words, and it
  excludes nobody. `COUNTRY_MARKERS` grew from 9 countries to ~32 and now means
  "location strings a profile in this country actually shows" rather than "things
  to deny". The new bucket ranks at `RANK_COUNTRY_POS = 15`, beside the city
  bucket — in Tier-2 it *is* the location signal, so it outranks the secondary
  skill groups.

  **E3 + E4 — eight paid slots, fewer than eight searches.** Every slot is a
  billed SERP call. The dedupe-after-fitting from E1 already stopped paying twice
  for byte-identical strings; what remained was the slot accounting. The ask-verb
  variants ("hiring" + role noun, and three more) were appended at the end of the
  core matrix, so whenever a JD had three or more skill groups — most JDs — the
  structured cores filled all eight slots first and the ask variants were
  computed and thrown away. They now go in their own list with
  `ASK_RESERVED_SLOTS = 2` held back for them; a shared `assemble()` helper fills
  the reservation, then hands any unused reserved slot back to the structured
  list, so nothing is wasted and the precision query stays first (the pipeline
  runs queries in order and stops when it has enough). `TIER1_QUERY_LIMIT` and
  `TIER2_QUERY_LIMIT` are named constants now rather than an `8` and a `4`
  buried in two loops.

  44 new tests in `tests/test_location_strategy.py`, covering: twelve unlisted
  cities resolving to the right country; "Kochi, Kerala" and "Ahmedabad
  (Hybrid)" as JDs actually write them; longest-first and word-boundary matching;
  a listed city keeping its aliases; bare countries; genuinely unknown places;
  Remote/Hybrid not being places; the em-dash headline; Tier-2 asking for India
  positively and containing no `-"United States"`; the country group staying
  under what the negatives cost; ask variants actually reaching a tier; the
  reservation not leaving slots empty; and the ≤31-word invariant re-asserted
  across every kind of location. 351 tests, ruff clean, pyright clean,
  `tsc --noEmit` clean.

  Left for later, deliberately: **E2** (stop AND-ing four skill groups) needs a
  real yield comparison, not a guess. **E8** (Tier-2 gates on result count, not
  quality) waits for B1's snippet scoring. **E9** (Exa gets an operator-stripped
  Boolean string instead of a natural-language query) belongs with the provider
  work.
- [x] **A1 + B1 + B2 + B4 — read the free data first, then spend the money in the right order.**

  Four findings, one mechanism. The run was buying information it had already been
  given, and nothing capped how much of it it bought.

  **A1 — nine out of every ten search credits were thrown away.** Serper (and
  every other SERP provider) bills per *request*, not per result, and accepts up
  to 100 results in one. `xray_max_results` was 10. The same five credits that
  returned ~50 URLs now return ~500. It is one integer, and on its own it would
  have multiplied the bill rather than the yield — which is what the other three
  findings are for. `people_max_results` went 10 → 25 for the same reason.

  **B1 — the data that decides relevance was free, discarded, then bought back.**
  Every SERP result already carries a `title` and a `snippet`, and for a LinkedIn
  result those two fields hold the name, the headline and usually the location.
  The pipeline read neither. Every discovered URL got a paid profile fetch, then a
  contact waterfall, an LLM summary and an embedding — and the fit score was
  computed at step 6 of 8, *after* all of it. New `app/services/prescreen.py`
  scores title + snippet against the JD's skills using the same keyword-overlap
  shape as the real fit score, so the cheap ranking and the expensive one do not
  disagree, and `_profile_candidates` now walks the ranked list.

  The mechanism is **ordering, not exclusion**, and that is deliberate throughout.
  A snippet is a fragment — "500+ connections · See who you know" is a fact about
  LinkedIn's truncation, not about the person — and E7 already taught this
  codebase what happens when a fragment is treated as proof. Nothing is dropped;
  `len(records)` in equals `len(records)` out, and that invariant has its own
  test. Records with no snippet at all are tracked separately from records that
  had one and showed nothing, because "we were told nothing" must not be scored
  as "no overlap". Free records (people-provider, GitHub) sort ahead of ones
  needing a paid fetch, since profiling them costs nothing.

  **B2 — the location check ran after everything it could have saved.**
  `matches_location` was called on the *fetched* profile: one Exa call, one
  waterfall, one summary and one embedding after the snippet had already said
  "Seattle, Washington". Now `prescreen.location_conflict` demotes at discovery,
  on two conditions that must both hold — some country is identifiable in the
  text, *and* the required country is nowhere in it. The post-fetch check stays as
  the decision on real data. New `location.countries_in()` collects every country
  in a blob rather than stopping at the first, because a snippet can name a city,
  a country, an employer's head office and a university in one sentence.

  **B4 — nothing capped a run.** `max_candidates_per_run: 60` and
  `max_paid_fetches_per_run: 45`, two separate allowances because a
  people-provider record is already-structured data and a GitHub hit is one cheap
  REST call; neither should be locked out because the browser budget is gone. So
  the fetch cap `continue`s rather than `break`s. A run that stops on budget logs
  that it did, since otherwise it is indistinguishable from a run that found
  nobody. `prescreen_min_score` defaults to 0 — the pre-screen must not become a
  silent filter by default.

  **Two bugs found by writing the tests, both worse than the features.**
  `"in"` was in the country-alias table in lower case, so *every* string
  containing the English preposition resolved to India — "Based in Seattle,
  Washington" included. The location check was quietly useless in both directions:
  no foreign profile ever looked like a conflict, and no Indian role could be told
  apart from anywhere else. `"us"` had the same problem ("join us at Acme"). Both
  are genuine country codes when they arrive as one — "Bengaluru, IN" is a real
  location field — so they are kept and gated on capitalisation in the original
  text via `AMBIGUOUS_ALIASES`, not deleted.
  Second: `alembic/env.py` called `fileConfig()` without
  `disable_existing_loggers=False`, which sets `disabled = True` on every logger
  not named in `alembic.ini`. Harmless when `alembic upgrade` is its own process;
  in-process — how the migration tests run it — one upgrade left
  `app.services.*` permanently silent for the rest of the session. It surfaced as
  the new budget-log assertions passing alone and failing in the full suite. A
  run's log is the only account of what it chose to spend money on.

  48 tests across `tests/test_prescreen.py` (35: scoring, the unscoreable/no-overlap
  distinction, `needs_paid_fetch`, both conflict conditions, remote roles, stable
  ordering, the nothing-is-dropped invariant, the `IN`/`US` cases) and
  `tests/test_run_budget.py` (13, database-backed: the ceiling stops the loop, a
  ceiling of 0 still profiles one, budget stops are not counted as fetch failures,
  the progress bar still reaches 95%, the fetch allowance caps fetches while a
  free record behind six exhausted URLs still lands, and the two-slot run profiles
  the two best snippets rather than the first two Google listed), plus one in
  `tests/test_migrations.py` pinning the logger fix. 403 tests, ruff clean,
  pyright clean, `tsc --noEmit` clean.

  Now unblocked by B1: **E8** — Tier-2 currently decides whether to cascade on raw
  result count, and snippet scoring means it can gate on *scored* yield instead.
- [x] **A2–A5 — run every query, buy each profile once, batch GitHub.**

  Four findings, one theme: the run was paying for work it then threw away.

  **A2 — three of eight paid-for searches were discarded every run.** The parser is
  instructed to produce exactly eight Boolean X-Ray queries and is billed for all
  eight whether they run or not; `linkedin_xray_queries` was 5. Worse than the
  waste: `queries[:limit]` took the *first* five, not the best five, and the builder
  orders its output deliberately — the precision query first, the recall bets last —
  so the three deliberately-broad queries that exist to catch what the narrow ones
  miss were exactly the three never run. Now 8 (`config.py`, `.env`,
  `.env.example`; a pydantic default is inert while `.env` names the same key, so
  all three must move together).

  `run_xray_queries` also logs per-query yield: results returned, and `new` — URLs
  this query contributed that no earlier query had. That second number is the one
  that matters. A query returning 40 results of which 0 are new is a paid request
  that bought nothing, and there was previously no way to tell it apart from a
  query that carried the run. E8 and 4.8's adaptive budget both need this signal.

  **A3 — Exa was billed twice for every LinkedIn profile.** `/search` returns page
  contents alongside the results for the same credit. `_serp_exa` was asking for
  the contents, truncating them to a 300-character snippet, and dropping the rest —
  and the pipeline's next move for each LinkedIn URL was a `/contents` call for the
  very same profile. Two billed calls, one person, the second one buying text the
  first had already handed over. Now the search call asks for 8000 characters
  (`EXA_SEARCH_TEXT_CHARS`, matching what the embedder truncates to, so nothing
  that gets used is left behind), keeps it as `full_text` beside the unchanged
  300-char snippet the pre-screen reads, and `route_and_fetch_profile` returns that
  text instead of fetching. Both places that count money were taught the reuse is
  free: `prescreen.needs_paid_fetch` returns False for a record carrying text, and
  the pipeline's `paid_fetches` counter does not decrement the allowance for a
  no-op fetch — otherwise the saving would have shrunk the run's own budget.

  **A4 — the people-provider queries described almost nobody.** `" ".join(skills[:6])`
  sent "Python FastAPI Django AWS Docker Kubernetes" as one keyword string, asking
  for a person matching all six at once, and spent the entire per-run limit finding
  out they don't exist. Now one query per skill *cluster* from the JD's own skill
  matrix, where interchangeable skills already sit together — role title first
  (a people provider matches on job title far better than on a pile of
  technologies), then two or three skills from one cluster. Capped at four queries,
  since the per-run limit is 25 and more than four leaves too few slots each to
  justify a request. Per-query dedupe on canonical URL, per-query error isolation
  so one provider failure does not lose the rest, and the run limit still enforced.

  **A5 — twenty round trips to enrich twenty users.** The GitHub search API returns
  only `login` and `html_url`; the name, bio, company and location that stop
  candidates appearing as raw usernames need the full profile, and REST needs one
  request per user. New `fetch_users` takes them in a single GraphQL request with an
  aliased field per login (chunked at 100, GitHub's node limit for this shape), and
  the pipeline batches before the profiling loop rather than inside it — covering
  only the records the run ceiling can actually reach, so a run profiling 60 of 400
  does not enrich all 400. Three details that matter: GraphQL aliases cannot start
  with a digit or contain a hyphen and a login can do both, so the alias is the
  position (`u0`, `u1`) and the login stays in the argument; GitHub answers 200 with
  *partial* data, putting one bad login in `errors` and `null` in its alias while
  the rest resolve, so those are kept rather than discarded with the batch; and the
  nodes are translated back into REST field names (`html_url`, `blog`,
  `public_repos`) so the batching is invisible to the normalizer, the talent-pool
  classifier and the stored `github_meta` blob. No token means no GraphQL, so that
  path falls back to the per-user REST calls rather than returning nobody.

  **One bug found by the tests.** LinkedIn serves the same profile from a regional
  subdomain depending on where the search engine answering was located, so
  `in.linkedin.com/in/x`, `uk.linkedin.com/in/x` and `linkedin.com/in/x` are one
  person — and `canonical_url` treated them as three. Indian-market X-Ray searches
  return the `in.` form constantly, which is to say the most common result shape in
  this product's main market was arriving as two candidates and being paid for
  twice. Collapsed to the bare domain, and not generalised to other hosts:
  `gist.github.com` genuinely is not `github.com`.

  59 new tests. `tests/test_xray.py` (13 — every query within the limit runs, the
  limit is still a limit, per-query yield including the zero-new case, the query and
  scope recorded on each record, URL shapes of one profile collapsing to one
  record); `tests/test_github_source.py` (18 — one request for many users, REST-shaped
  payload, a hyphen-and-digit login, chunking past the node limit, one bad login not
  losing the others, non-200/non-JSON/network failure returning nothing rather than
  raising, the no-token REST fallback); `tests/test_discovery_batching.py` (19 —
  A4's per-cluster queries and their caps, the thin-JD and title-only fallbacks,
  one failing query not losing the others, A5's single batch and its ceiling, the
  per-user fallback for a login the batch missed, and A3 at pipeline level: text
  from the search call is not fetched again and does not spend the allowance);
  plus 3 in `tests/test_providers.py`, 4 in `tests/test_fetcher.py` and 2 in
  `tests/test_urls.py`. Six stubs in `tests/test_pipeline_guards.py` widened for
  `route_and_fetch_profile`'s new `record` argument. 462 tests, ruff clean, pyright
  clean, `tsc --noEmit` clean.

  Still open from this group: **E9** — `_exa_keyword_query` strips `site:`,
  AND/OR/NOT, `-negations` and parens, so Exa gets a flattened version of a query
  the parser wrote precisely.
- [x] **1.1 / 1.2 + C — parallelism, shared clients, batching.**

  Six changes, one theme: the profiling loop did everything one candidate at a
  time, opened a fresh network connection for every single call, and re-fetched
  or re-computed things it already had. Together they were the reason a run that
  should take a couple of minutes took much longer and cost more.

  **1.1 / 1.2 — profile candidates in concurrent waves instead of one by one.**
  The old loop fetched a profile, waited, scored it, waited, wrote it, then
  started the next person — so every network round trip was time the whole run
  spent idle. Now the loop gathers candidates into waves of `PIPELINE_CONCURRENCY`
  (default 8) and does all of a wave's read-only network work at once
  (`asyncio.gather`), then writes that wave's results to the database one at a
  time. The split is deliberate and load-bearing: the async database session is a
  single connection and is *not* safe to share across concurrent tasks, so the
  network fan-out is parallel while the writes stay serial. A run profiling 60
  candidates now overlaps 60 fetches into roughly 8 waves rather than 60 sequential
  stalls. The per-run candidate ceiling and the paid-fetch budget are still
  enforced — a wave is sized to `min(concurrency, remaining ceiling)`, and the
  paid-fetch count is charged before a wave launches so the budget can't be
  overrun mid-wave.

  **C1 — one shared connection per service, not a new one per call.** Every
  provider call was opening its own `httpx.AsyncClient`, doing a TLS handshake,
  making one request, and throwing the connection away — dozens of times a run.
  New `app/core/http.py` keeps a small pool of reusable clients, one per "family"
  of service (people providers, email verifiers, Exa, Serper, Bing, GitHub,
  Gravatar), so requests to the same service reuse a warm, keep-alive connection.
  The pool is keyed by `(event-loop id, family)` so a client built on a loop that
  has since closed is never handed out again — that exact mismatch is the classic
  "Event loop is closed" crash, and the key prevents it. `providers.py`,
  `fetcher.py`, `github_source.py` and `waterfall.py` were all moved onto the pool
  (timeouts became per-request arguments), and `main.py` closes the pool on
  shutdown, before the database engine is disposed, because the clients live on
  that same loop.

  **C2 — one browser per run when a browser is available.** The optional Crawl4AI
  fetcher was starting and tearing down a headless browser for each page it
  scraped. New `open_shared_crawler()` starts one browser at the top of the
  profiling run and hands it to every fetch that needs it, closing it once at the
  end — and yields `None` (no browser, no error) when Crawl4AI isn't installed, as
  it isn't in local development, so the graceful-degradation path is unchanged.

  **C3 — embed a whole wave in one call.** Turning candidate text into embedding
  vectors was one API call per candidate. A wave's texts now go through
  `build_embeddings_with_flag` in a single batched call, so 8 candidates cost one
  round trip instead of eight.

  **C4 — reuse the job's skill embedding instead of recomputing it every run.**
  The job description's skills are embedded to score candidates against; that
  vector was rebuilt on every run even though the skills rarely change. It's now
  stored on the job row (migration `0009`) with a fingerprint of the skills text,
  and reused whenever the fingerprint matches — only real API-generated vectors are
  cached, never the offline fallback, so a cached vector is always a genuine one.

  **C5 — load the talent-pool skill cards once, not per candidate.** The
  classifier's skill cards were being read from the database inside the per-candidate
  loop. They're now loaded once before the loop and passed in.

  **One bug found by the tests.** After the rewrite, the "run budget reached" log
  line stopped firing when it was the *candidate ceiling* (not the paid-fetch
  budget) that ended the loop, because candidates past the cut-off were never
  counted as skipped. Fixed by adding the remaining unprocessed records to the
  skipped count after the wave loop, so the log reflects reality again.

  New `tests/test_http_pool.py` (6 — same family returns the same client, different
  families get different ones, a closed client is rebuilt, a client from another
  event loop is never reused, `aclose_all` empties the pool, and `client_ctx` keeps
  the pooled client open on exit). Existing fetch stubs across
  `test_run_budget.py`, `test_pipeline_guards.py` and `test_discovery_batching.py`
  were widened to accept the new shared-`crawler` argument. 468 tests, ruff clean,
  pyright clean, `tsc --noEmit` clean. Committed as `120a41a`.
- [x] **D — fit-scoring accuracy and tagged embeddings.**

  The engine was finding the right people and then ranking them wrong. Six
  changes fix how a candidate's score is computed so the number on the card
  means what a recruiter thinks it means.

  **D1 — skill matching that reads whole words, through an alias map.** The old
  score checked `skill in text`, so "Go" matched "Django", "Google" and
  "algorithm", and "R" matched essentially every profile ever written. Each
  candidate was inflated by a different, accidental amount — which scrambles a
  ranking worse than a uniform error would. New `skill_present` matches single
  words only on word boundaries and multi-word skills ("machine learning") as a
  phrase, and a small alias map treats "Go"/"Golang", "postgres"/"PostgreSQL",
  "k8s"/"kubernetes", "js"/"node"/"JavaScript" and the like as the same skill,
  so a genuine match isn't missed just because the profile spelled it
  differently.

  **D2 — a score that means the same thing on every job.** The old score divided
  hits by the total number of skills the JD listed, so a job that happened to
  extract 30 skills made everyone look weak and a job with 4 made everyone look
  strong — "above 70" meant something different per role. The score is now the
  mean of each skill *group's* coverage, so it measures how broadly a candidate
  covers the role's skill categories rather than a raw count, and 70 is 70
  across jobs.

  **D3 / D5 — score the candidate's real profile, not the page around it.**
  `raw_bio` is the unedited LinkedIn page markdown, complete with the "People
  also viewed" sidebar and recommended-job blocks — so a skill in a *stranger's*
  headline counted for this candidate, and the first several thousand characters
  the summary and embedding saw were often page header rather than Skills and
  Experience. New `build_candidate_text` builds the scoring/embedding/summary
  text from the structured LinkedIn parse (name, headline, skills, and each
  role's title/company/description) when it's available, and falls back to
  `raw_bio` for GitHub-only or open-web candidates who have no structured
  profile.

  **D4 — take seniority into account.** The JD's parsed seniority and years were
  extracted and then never used, so a two-year engineer whose profile dodged the
  negative keywords ranked purely on skill words. New `seniority_penalty` scales
  the score down when the role wants senior-and-above (or several years) and the
  candidate's own text carries junior markers ("intern", "graduate", "fresher").
  It's deliberately the modest, high-signal half — exact tenure from the messy
  experience-date strings isn't attempted, because dividing a score by a noisy
  number introduces its own errors.

  **D6 — keep real embeddings apart from placeholder ones.** When no embedding
  API is configured the engine uses a deterministic hash "embedding" so the
  pipeline still runs — but those vectors aren't semantic, and letting them into
  a similarity search returns meaningless neighbours. Candidates now carry an
  `embedding_is_semantic` flag (migration `0010`), the pipeline sets it per
  candidate, and semantic search both refuses to run when the *query* couldn't be
  truly embedded and filters to rows whose embedding is genuinely semantic — so
  search results stay meaningful in offline mode instead of returning noise.

  New `tests/test_scorer.py` (17 — word-boundary and alias matching, the
  group-normalised scale, cross-job comparability, the seniority penalty in
  isolation and through the semantic blend, structured-vs-raw candidate text,
  and the existing cosine/semantic-blend behaviour). 478 tests, ruff clean,
  pyright clean, `tsc --noEmit` clean.
- [x] **2.1 + 2.4 — HNSW index and filter-before-limit.**

  Two search defects, one fast to hit, one that silently returns wrong results.

  **2.1 — index the vector column.** The `embedding` column had no index, so
  every semantic search was an exact sequential scan: PostgreSQL computed a
  1536-number cosine distance for *every* candidate row, then sorted them. Fine
  at a few hundred people, linearly slower as the Talent Lake fills up. Migration
  `0011` adds an HNSW index (`vector_cosine_ops`, matching the cosine distance the
  query uses). HNSW rather than IVFFlat because the pool grows continuously and
  never has a natural "retrain" moment — HNSW needs no training step. The index is
  **partial** (`WHERE embedding_is_semantic`), mirroring exactly the D6 filter the
  query applies: the hash-fallback vectors are never returned by search, so
  indexing them would only bloat the graph. When a later run backfills a real
  vector and flips the flag, that row enters the index automatically.

  **2.4 — apply the fit-score floor before the limit, not after.** The endpoint
  limited to N rows in SQL and *then* dropped the ones below `min_fit_score` in
  Python — so "give me 25 candidates scoring 80+" could return 3, because the 25
  slots were spent on the closest rows by similarity, most of which failed the
  floor and were thrown away. The floor is now a SQL `WHERE`, so the limit only
  ever counts rows that already qualify. A recruiter asking for 25 strong matches
  now gets 25 whenever 25 exist.

  New `tests/test_semantic_search.py` (2 — the floor is applied before the limit,
  and non-semantic rows are never ranked) and an assertion added to the migration
  test that `0011` creates a partial HNSW index. 480 tests, ruff clean, pyright
  clean, `tsc --noEmit` clean.
- [x] **4.1 — search the internal pool before spending API calls.**

  Until now the Talent Lake was write-only. Every run started external
  discovery from scratch — a paid SERP query, a paid profile fetch, a contact
  waterfall, an LLM summary and an embedding — even for people already stored
  with a complete profile and a real embedding from a previous run. The same
  candidate could be rediscovered and paid for on every job. This adds a Phase 0
  stage that reads the pool first.

  **How it works.** Before any external call, `_source_internal_pool` embeds the
  job's skill matrix once (reusing the cached JD vector when the fingerprint
  matches, so it usually costs nothing), then ranks the stored candidates by
  cosine distance to it — entirely in PostgreSQL, using the new HNSW index from
  2.1. Only genuinely semantic rows are considered (the D6 flag), and anyone
  already linked to this job from a previous run is excluded. Each hit is
  re-scored against *this* job with its stored embedding — no API cost — and
  those clearing the fit floor are attached as `JobCandidate` rows tagged
  `source_channel="INTERNAL_POOL"`. The UI shows a violet "From pool" badge so a
  recruiter can see which candidates were recycled versus freshly found.

  **The external target then shrinks.** `_external_target` subtracts the internal
  yield from `linkedin_min_target`: a run that already has 12 good people from
  the pool asks the external providers for 8 more, not 20. But a floor
  (`internal_pool_external_floor`, default 50% of the base target) is always
  kept, so even a mature pool can't drive fresh discovery to zero — the pool
  still needs new blood to keep growing. Finally, `_profile_candidates` drops any
  discovered record whose identity key was already attached from the pool, so a
  person found for free is never then rediscovered and paid for.

  **A deliberate limit.** When the JD embedding is only the offline hash fallback
  (no embedding API configured), the stage returns nothing and the run discovers
  externally as before — cosine ranking over hash vectors would be noise, and
  recycling at random is worse than not recycling. Keyword-only pool search is
  deferred.

  Four new tuning settings (`internal_pool_enabled`, `internal_pool_max`,
  `internal_pool_min_fit`, `internal_pool_external_floor`) in `config.py`, `.env`
  and `.env.example`. New `tests/test_internal_pool.py` (6 — a fitting pooled
  candidate is attached for free and tagged INTERNAL_POOL, non-semantic rows are
  ignored, a low-fit pooled candidate is rejected, the disabled flag is a no-op,
  the external target drops by the pool yield but never below the floor, and a
  pooled candidate is not re-profiled). 486 tests, ruff clean, pyright clean,
  `tsc --noEmit` clean.
- [x] **4.10a — seen-URL ledger, run records, stale-run reaper.**
  A re-run of the same job is now cheap and honest. Three pieces:
  - **Seen-URL ledger** (`sourcing_seen_urls`, unique on `(job_id, url)`):
    before enrichment, every discovered URL is canonicalised the same way
    dedupe does and checked against what earlier runs already saw for this job.
    A repeat costs one index lookup instead of a fetch + summary + embedding; a
    record with no usable URL is always kept (it can't be checked, and dropping
    it would lose a candidate). Lives in `run_records.filter_unseen`, wired into
    the pipeline as stage 2b right after discovery.
  - **Run records** (`sourcing_runs`): `run()` opens a `RUNNING` row at the
    start (`start_run`) and closes it at the end (`finalize_run`), which counts
    the job's candidate links and sets `COMPLETE` when that meets target or
    `COMPLETE_UNDER_TARGET` when it falls short — so a thin run is visible as
    such. Each row captures trigger, counts (queries issued, URLs seen, new
    candidates, internal-pool hits) and timings.
  - **Stale-run reaper**: the existing job-state reaper (any SOURCING job with
    no heartbeat for >30 min → FAILED) now also calls
    `run_records.fail_active_runs`, so an orphaned `RUNNING` row is closed to
    FAILED instead of spinning forever in the runs list.
  - Surfaced end-to-end: `GET /runs` returns real run history (joined to the job
    title), and the `/runs` page now shows actual runs — status badge, new
    candidates, how many came from the pool, URLs seen, start time — instead of
    faking runs from the jobs list.
  Persistence kept out of `pipeline.py` (models in `sourcing_run.py`, logic in
  `run_records.py`) so the pipeline still reads as a sequence of stages.
  Migration `0012` (verified applying on a bare DB by `test_migrations.py`).
  New `test_run_records.py` covers the ledger (records new, skips a URL a prior
  run saw even in a different shape, dedups within a batch, keeps URL-less
  records) and the run lifecycle (COMPLETE vs COMPLETE_UNDER_TARGET, tolerates
  no run, reaper closes RUNNING rows). 496 tests, ruff clean, pyright clean,
  `tsc --noEmit` clean.
- [x] **3.1 + 3.2 — channel reality and real sending.** Email is the one
  channel a tool can actually send, so it now sends for real through Resend
  (`email_sender.py` — never raises; returns a structured `{ok, ...}` so a
  provider refusal becomes a recorded FAILED event and a 502, not a 500). The
  send rules live in `outreach.py`, apart from HTTP, so they're unit-testable:
  EMAIL auto-sends and picks the best (verified, then most-confident) address on
  file; LINKEDIN/WHATSAPP can't be sent by any tool, so "I sent it" writes a
  MANUAL SENT event — that real `sent_at` is what the follow-up cadence (3.4)
  will schedule from, instead of drifting off the draft time. WhatsApp stays
  gated behind `whatsapp_enabled` until a template + credentials land. Every
  send advances the funnel once (NOT_CONTACTED → CONTACTED) without knocking a
  candidate who already RESPONDED back a step. New `OutreachEvent` timeline
  table (migration `0013`, verified on a bare DB by `test_migrations.py`) keyed
  to the job-candidate link, so `INBOUND` reply capture (3.3) reuses the same
  spine. Endpoints: `POST /jobs/{job}/candidates/{cand}/send` and
  `GET .../outreach` (timeline, newest first). Frontend outreach tab gets a real
  "Send email" button (when an address exists) and an "I sent it on LinkedIn"
  confirmation, surfacing provider errors inline. `test_email_sender.py` (Resend
  success, unconfigured, 401, 422 unverified-domain, network error, reply-to)
  and `test_outreach.py` (email → SENT + funnel advance; no address → 400;
  provider refusal → FAILED event + 502; LinkedIn → MANUAL SENT; WhatsApp
  refused while off; follow-up doesn't regress RESPONDED; unknown channel;
  missing link → 404). 515 tests, ruff clean, pyright clean, `tsc --noEmit`
  clean.
- [x] **3.3 + 3.4 — reply capture and the follow-up sequence.** The opener was
  never the point; disciplined follow-up is. A candidate is now *enrolled* in a
  follow-up cadence the moment a real message goes out (email or a confirmed
  manual LinkedIn send), tracked by one `OutreachEnrollment` row per
  job-candidate link (migration `0014`, verified on a bare DB by
  `test_migrations.py`). The schedule is anchored to the real `sent_at` of the
  previous message, never the draft time, so it can't drift: three follow-ups at
  +3 days / +1 week / +2 weeks (`FOLLOWUP_DELAYS_HOURS`, tunable). Stop rules
  matter more than the copy and live in `cadence.py`: any reply stops it, a "no"
  stops it *permanently* (a late manual send can't revive a declined thread),
  never more than three follow-ups, and a new opener for the same person
  supersedes their other live cadence so two jobs never chase one candidate.
  Channel switch beats repetition — after two silent LinkedIn attempts a due step
  moves to a verified email if one exists; if there's no email it pauses and
  surfaces as a task rather than silently retrying. A Celery Beat tick
  (`app/tasks/cadence.py`, every `CADENCE_TICK_SECONDS`) claims due enrollments
  with `SELECT ... FOR UPDATE SKIP LOCKED` and auto-sends the email steps.
  Reply capture (3.3): a paste-the-reply box on the outreach tab sends the text
  to the AI (`cadence_draft.py`), which classifies interest, extracts notice
  period / salary / email / phone, and drafts a response; the reply is recorded
  as an `INBOUND` event on the same timeline, the funnel status updates, and the
  cadence stops. Everything degrades without an LLM (keyword read of the reply,
  per-step template follow-ups). Endpoints: `POST .../reply` and
  `GET .../enrollment`. Frontend shows a follow-up status chip per candidate and
  the reply box with the extracted facts and suggested reply. `test_cadence.py`
  (enroll on opener, reschedule from send time, complete after three, reply
  stops, decline is permanent, supersede across jobs, claim-due window, LinkedIn
  → email switch, pause when no email) and `test_cadence_draft.py` (LLM extract,
  decline forces REJECTED, fallback hard-no + neutral, per-step drafts). 531
  tests, ruff clean, pyright clean, `tsc --noEmit` clean.
- [x] 6.1 + 6.2 — Today dashboard and Outreach nav.
  Rebuilt the dashboard home (`frontend/app/page.tsx`) from a report of counters
  and jobs into a candidate-level **worklist** in priority order: (1) replies to
  answer (RESPONDED/INTERESTED), (2) follow-ups due (a PAUSED manual step or an
  ACTIVE email step past its send time), (3) new candidates (stage SOURCED),
  newest first. Each row deep-links to the person on their job page via a new
  `?tab=` query param (job detail reads it with `useSearchParams`). Backend:
  new `GET /dashboard/queue` (`dashboard.py`) returns the three sections with true
  totals, capped at `QUEUE_LIMIT=50`; future-dated email steps stay off the list
  because they auto-send themselves. Added the **Outreach** sidebar section
  (`components/sidebar.tsx`) and a cross-job Outreach page
  (`frontend/app/outreach/page.tsx`) showing replies + follow-ups. Frontend types
  (`DashboardQueue`, `QueueReply`, `QueueFollowup`, `QueueNewCandidate`), the
  `fetchDashboardQueue` helper, and a `mockDashboardQueue` producer. Tests:
  `test_dashboard_queue.py` (4 — replies surface, only SOURCED are "new", paused +
  overdue followups appear but future ones don't, empty queue). 536 tests, ruff
  clean, pyright clean, `tsc --noEmit` clean.

- [x] **Free-first self-reliance — free-first search, escalation gate, sourcing
  trail, uniform profiles.** The tool now looks for people with free sources
  first and only spends money on the shortfall.
  *Free-first ordering (#27/#28).* `xray.xray_search` / `run_xray_queries` thread
  a `paid` flag down to `providers.serp_search`, which uses free Bing when
  `paid=False` and the paid federation loop only when `paid=True`. The pipeline
  runs the whole free pass first, scores the candidates, and escalates to paid
  **only for the gap** — when fewer than the target 20 candidates clear fit ≥ 55
  (`linkedin_min_target=20`, `internal_pool_min_fit=55.0`). A free run that
  already yields 20 good people never touches a paid provider.
  *Uniform profiles regardless of source (#31).* `normalizer.normalize_candidate`
  parses LinkedIn markdown for LinkedIn-sourced records and accepts an equivalent
  `structured_profile` (built upstream by an LLM extraction) for open-web / GitHub
  records, so a free profile carries the same name / headline / company / skills /
  experience shape as a paid LinkedIn one — a free result no longer looks empty
  next to a paid one. Pinned by a parity test that asserts a free CRAWL4AI profile
  matches a paid LinkedIn profile field-for-field and is genuinely non-empty.
  *Per-candidate sourcing trail (#29/#30).* Each stored candidate carries a brief,
  plain-language `sourcing_trail` (`search` / `fetch` / `contact` lines plus the
  underlying `search_paid` / `fetch_source` / `contact_method` / `contact_verified`
  facts), built entirely from data the pipeline already has and stored on
  `CandidateProfile.raw_data` (no migration). `CandidateRead` lifts it into a typed
  pydantic field defensively; the candidate drawer shows a "How we found them"
  section with the three lines. So against each profile the user can see briefly
  what was involved in getting it. 547 backend tests (incl. 7 sourcing-trail + 4
  profile-parity tests), ruff clean, pyright clean, `tsc --noEmit` clean.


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

**Mail provider: Resend (revised 2026-08-14).** Supersedes the Gmail-OAuth
decision below. The user asked for a Resend key slot, which settles it. Resend
needs one API key and a domain verified by DNS; mail goes out as
you@your-domain, so replies land wherever that domain's MX points. Free tier is
3,000 a month / 100 a day. It sends but does not read, so automatic reply capture
(3.3) needs a separate mechanism — Resend inbound webhooks, or IMAP on the
mailbox the domain delivers to. Decide that when 3.3 is built, not now.

**Mail provider: Google (superseded).** Use the Gmail API via OAuth (not
SMTP/IMAP) — one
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
