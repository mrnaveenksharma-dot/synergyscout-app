# Synergy Scout — Build Blueprint

A from-scratch specification for an AI recruitment sourcing platform, written
after building one and finding out where it goes wrong. Self-contained: it
assumes no access to any existing code.

**The goal the whole product serves:** find a suitable candidate, get a real
contact detail for them, send them a real message, and handle their reply. Every
phase below is judged on whether it moves that forward. A beautiful dashboard
that never sends a message is worth nothing.

---

## 1. The one decision that matters most

Sourcing costs money per candidate. Search APIs, profile fetches, email
verification, and AI summaries are all billed per call. So the order in which
you do things *is* the product's unit economics.

The naive order — and the one almost every build lands on by accident — is:

```
search → fetch every profile → enrich every profile → verify every email
       → summarise every one → score them → show the good ones
```

That pays full price for every candidate, then throws most of them away. The
score arrives second-to-last, after every expensive call has already been made.

Build it the other way round from day one:

```
search → score the free search snippet → drop the obvious misses
       → fetch only survivors → score again on real data → drop more
       → enrich only the top slice → verify only those you will contact
       → summarise only those a human will read
```

Each stage is a funnel with a budget. The search snippet a search API already
gives you for free — name, headline, a line of text — is enough to reject a large
share of results. Rejecting there costs nothing.

Retrofitting this is painful, because by then the pipeline is one long function
where every step assumes the previous one ran on everything. Design it as a list
of filters from the start.

**The second decision:** search your own database before you spend anything. Once
you have run a few searches you already hold profiles. A new role is often partly
satisfied by people you have already paid for. This is only cheap if you build it
early — as an afterthought it means backfilling embeddings for every stored
profile.

---

## 2. Shape of the system

Four pieces, and the reasons for each:

| Piece | Job | Why separate |
| --- | --- | --- |
| **Web API** | Answers the UI, starts jobs | Must stay responsive |
| **Worker** | Runs the actual sourcing | A search takes minutes; an HTTP request must not |
| **Database** | Candidates, jobs, messages | The asset you are building |
| **Queue** | Hands work from API to worker | Survives a restart mid-run |

A sourcing run takes minutes to tens of minutes. If the API does the work
itself, the browser times out, a refresh restarts it, and a crash loses
everything. Split this on day one — moving it later means unpicking every place
that assumed it could see the result immediately.

**Suggested stack**, though little here is load-bearing: Python with FastAPI for
the API (the ecosystem for this kind of scraping and AI glue is Python's), a task
queue with a Redis broker for the worker, PostgreSQL for storage, and any modern
frontend framework for the UI.

**PostgreSQL specifically, with the `pgvector` extension.** You need semantic
search ("find me people like this") which means vector similarity, and you need
ordinary relational queries for everything else. Postgres does both, so there is
no second datastore to keep in sync.

---

## 3. Data model

Seven tables. The notes are the parts that hurt if you get them wrong.

**`candidate_profiles`** — a person, independent of any role. The important field
is `dedupe_key`, discussed in §4, with a real unique constraint on it. Also:
`embedding` (a vector column) for semantic search, and the source URLs you found
them at.

**`contacts`** — one row per email or phone, not columns on the candidate. People
have several, they get verified at different times, and you need to record *how*
you found each one and how confident you are. As columns this becomes
`email_1`, `email_2`, `email_verified`, `email_2_verified` within a month.

**`job_descriptions`** — the role, plus the parsed structure (skills, seniority,
locations) and the generated search queries.

**`job_candidates`** — the join between a person and a role, and where the
pipeline stage lives (`sourced`, `screened`, `contacted`, `replied`,
`interviewing`, `offered`, `rejected`). The stage belongs here, not on the
candidate: the same person can be a strong fit for one role and wrong for
another, at different stages, simultaneously.

**`outreach_messages`** — every message sent and received, with the channel,
provider message ID, timestamps, and thread identifier. Needed for reply
matching (§8) and for not messaging someone twice.

**`sourcing_runs`** — one row per run: which queries ran, what each provider
cost, how many candidates survived each funnel stage, start and end time. This
is what makes cost visible. Without it you cannot answer "why did that run cost
$14" and you cannot detect a run that died halfway.

**`seen_urls`** — every URL a search has returned, with the run that found it.
Searches overlap heavily; the same profile URL comes back across runs. Checking
this table before fetching is the single cheapest saving in the system.

**Two schema decisions to make on day one, not later:**

Add a nullable `owner_id` column to every table that holds user data, even
though you are the only user. It costs nothing now. Adding it later, once there
is data, is a migration with a backfill and a period where half the rows are
unattributed.

Create the `pgvector` extension inside your first migration, not by hand. If it
is a manual step, your migrations will not run on a fresh database, and you will
find that out on the day you deploy.

---

## 4. Duplicate detection — get this right first

This is the defect most likely to quietly corrupt your data, and it is worth
stating plainly because the wrong version looks reasonable.

The tempting rule is: same name and no conflicting profile links means the same
person. That merges every two people who share a name. "James Smith with no
GitHub link" is not an identity — it is thousands of people.

**The rule that works:** only merge on a *strong* identifier — a LinkedIn URL, a
GitHub URL, a verified email, or a verified phone number. If a new profile has
none of these, insert it as a new record even at the risk of a duplicate. A
duplicate is a tidy-up job. A wrong merge destroys two people's data and is
unrecoverable, because you cannot tell afterwards which facts belonged to whom.

Normalise URLs before comparing them, or the rule does not fire. All of these
are one person:

```
https://www.linkedin.com/in/jane-doe-123/
http://linkedin.com/in/jane-doe-123
linkedin.com/in/jane-doe-123?trk=public_profile
LinkedIn.com/in/Jane-Doe-123/
```

Write one canonicalisation function — lowercase the host, strip `www.`, drop the
scheme, remove tracking parameters, strip the trailing slash — put a unique
index on the result, and use it everywhere. Not five slightly different inline
versions.

---

## 5. Security — the parts that actually bite

Not a compliance checklist. These are the specific holes this kind of
application has, and every one of them was in the build this document comes
from.

**Authentication from the very first commit.** This is the one to not defer. The
app stores a dozen provider API keys and can spend money. An unauthenticated API
on a published port is someone else's billing account. Retrofitting is
disproportionately expensive because it touches the frontend's entire request
layer as well as the backend.

For a single operator you do not need user accounts. One password, a hashed
credential, a signed session cookie. Three details worth copying:

- Derive the cookie's signing key *from the password hash*. Then changing the
  password automatically invalidates every existing session, with no session
  store to clear.
- Apply the auth check at the router level, once, so a newly added endpoint is
  protected by default. Per-endpoint decorators are a mechanism for forgetting.
- Test it with a sweep that reads your own route list and asserts every endpoint
  rejects an anonymous caller — and treat a *crash* before the auth check as a
  failure too, not just a success. That test catches the endpoint someone adds
  outside the protected router next year.

**First-run setup is the subtle one.** If the app ships with no password and
anyone can set it, whoever finds the port first owns the instance. Accept the
initial password only from the machine running the server. Watch out for
containers: Docker rewrites the sender's address, so your own browser arrives
looking remote and gets locked out of setup entirely. Needs an explicit,
default-off opt-in for private network ranges.

**Never let a caller choose an address the server will fetch.** You will want
this feature — pointing at a local AI server instead of a hosted one is
genuinely useful. But a server that fetches arbitrary URLs and returns the
response is a window into your private network. Allow only `http`/`https`,
resolve the hostname and reject private, loopback and link-local addresses, and
do not return the response body in error messages. Local AI servers need a
deliberate default-off setting to permit loopback.

**Never build a database query by pasting text into it.** Especially not text
that came from an AI model or a job description — treat both as untrusted.
Use structured or parameterised queries throughout.

**Guard your own settings endpoint.** If the settings screen can write any
configuration field, it can overwrite the stored password hash — locking you
out, or clearing it and making the app claimable by anyone again. Allowlist the
fields it may write.

**Do not combine a wildcard CORS origin with credentialed requests.** It lets
any website you happen to visit drive your API using your logged-in session.
List exact origins.

**Rate-limit, with a much tighter budget on the login route** than on everything
else, since that is the one worth guessing at. Use a sliding window rather than a
fixed one; a fixed window lets an attacker spend two full budgets back to back
across the boundary.

---

## 6. Correctness traps in the pipeline

**One run, one transaction boundary per candidate.** If a run writes candidates
as it goes and dies halfway, you get a half-populated role with no marker saying
so. Commit per candidate, record progress in `sourcing_runs`, and have a reaper
that marks runs stale if they stop reporting. Otherwise the UI shows "sourcing…"
forever and the only fix is editing the database.

**Never fabricate a confidence score.** If a provider returns no confidence for
an email, store null. Do not substitute a plausible default like 0.5. A made-up
number is indistinguishable from a measured one downstream, and you will make
send-or-not decisions on it.

**Do not store a row for a fetch that returned nothing.** An empty profile
record is worse than no record: the deduplicator now believes it knows this
person, and the real profile gets merged into the empty one.

**Fail loudly at the boundaries.** Wrapping every provider call in a catch-all
that returns an empty result means a mis-typed API key looks exactly like "no
candidates matched". Log what failed and surface it in the run record.

---

## 7. Search query generation

Boolean search strings — the `site:linkedin.com/in "python" "senior"` kind —
are how you search professional profiles through a general search engine. Four
things go wrong:

**Length.** Search engines silently truncate long queries, typically around 32
words. A generated query with fifteen skills quietly loses the second half, so
the query you debug is not the query that ran. Enforce a word budget and pick
the highest-signal terms.

**Generic titles.** "Engineer" or "Manager" matches almost everything, and
generating a query from one produces noise. Detect and require additional
qualifiers.

**Near-duplicate queries.** Five generated queries that differ by one synonym
return substantially the same results — and you pay for each. Deduplicate after
normalising, before spending.

**Location.** Two failures. Cities not in your list get dropped silently, so a
role in an unlisted city searches nowhere. And matching a country by *excluding*
markers of others is fragile — a profile that mentions two countries defeats it.
Use positive markers instead, and always fall back to a broader search rather
than an empty one.

Log the exact final query string. When results are bad, the first question is
always "what did we actually search for?"

---

## 8. Outreach — the half that gets skipped

Everything up to here produces a list. The product's stated goal is a
conversation. This section is what makes the difference, and it is routinely
under-built because a candidate list *looks* like the finished product.

**Be honest about channels.** A UI offering email, LinkedIn message, and
WhatsApp implies all three work. If only email is wired up, the others are lies
that lose you candidates — you mark someone contacted who never heard from you.
Show a channel as unavailable until it genuinely sends.

**Use a proper email API, not raw SMTP.** OAuth-based provider APIs (Gmail,
Microsoft Graph) get you thread IDs, delivery status, and deliverability that
does not land in spam. SMTP with a password is worse on all four.

**Reply capture is the hard part and the whole point.** Sending is easy. Knowing
someone answered requires matching an inbound message back to the candidate and
the role, then stopping any scheduled follow-ups for that person immediately.
Match on thread ID first, message headers second, address last. Design for it
before you send anything: retrofitting reply matching onto messages you did not
record thread IDs for is not possible.

**Follow-ups need a stop condition.** A sequence of two or three messages, days
apart, with any reply cancelling the rest, and a hard cap per person regardless
of state. The failure to avoid is a bug that sends a fourth follow-up to someone
who already said no.

**Rate-limit your own sending.** New mailbox, a hundred cold emails in an hour,
domain reputation gone. Small daily caps that grow slowly.

---

## 9. Performance, once it is correct

Do this after the funnel and after correctness. Optimising a pipeline you are
still restructuring wastes the work.

**Do independent work concurrently.** Sourcing is almost entirely waiting on
other people's APIs. Fetching thirty profiles one at a time is thirty round trips
in series. Bound the concurrency per provider to respect rate limits.

**Reuse one HTTP client.** A fresh connection per call means a fresh TLS
handshake per call — roughly 100–200ms of pure overhead, multiplied by every
candidate.

**Batch the batchable.** Embeddings, and any provider with a bulk endpoint. One
request for fifty items instead of fifty requests.

**Index the vector column** once you have more than a few thousand profiles, or
similarity search degrades into a full scan.

**Filter before you limit, not after.** Fetching the closest 100 vectors and
*then* applying the "must be in Europe" filter can return three results from a
database full of matches. The filter must be part of the query.

---

## 10. Order of work

Each phase leaves something that works. Do not reorder the first two.

**Phase 0 — foundations.** Tests against a real PostgreSQL (not an in-memory
substitute; your bugs will be in vector queries and unique constraints, which
substitutes do not model), migrations that run on an empty database, continuous
integration, and linting. This feels like a detour on day one and pays for
itself within a fortnight — every later phase is a change to something already
working, and without tests you cannot tell what you broke.

**Phase 1 — authentication.** Before there are keys worth stealing, and before
there is a frontend request layer to rewrite.

**Phase 2 — the funnel, correctly.** Data model, deduplication, canonical URLs,
transaction boundaries, run records. Get one role end to end producing a correct
candidate list. Slow is fine.

**Phase 3 — search quality.** Query generation, snippet pre-scoring, per-run
budget, internal-pool-first. This is where cost per candidate drops sharply.

**Phase 4 — outreach.** Email sending, reply capture, follow-up sequences. The
first phase that achieves the actual goal.

**Phase 5 — performance.** Concurrency, shared clients, batching, indexes.

**Phase 6 — the surface.** A dashboard answering "what needs me today", not
vanity totals. Candidates who replied, runs that stalled, follow-ups due.

**Phase 7 — more channels.** LinkedIn, WhatsApp. Each behind a flag, each shown
as unavailable until real.

---

## 11. Things to decide once, in writing

- **Cost ceiling per run**, enforced in code, not aspirational. Providers bill
  per call and a bug that loops is expensive before it is noticed.
- **What "verified contact" means.** One provider saying yes? Two? Pick, and
  store which provider said it and when.
- **Which model does what.** A cheap model for classification and scoring, a
  capable one for summaries a human reads. Not one model everywhere.
- **What happens to a candidate who says no.** They stay in the pool, marked, so
  they are not re-contacted for the same role — and are still findable for a
  different one.

---

## 12. Signs it is going wrong

- You cannot say what a run cost. → No run records.
- The same person appears twice, or two people merged. → §4.
- The UI says "sourcing" for an hour. → No stale-run reaper.
- Results got worse after a query change. → Not logging final query strings.
- Everything works locally, nothing works deployed. → Migrations have manual
  steps; the extension is not in migration one.
- The candidate list is good and nobody has been contacted. → Phase 4 was
  skipped. This is the most common way this product fails.
