"""End-to-end sourcing pipeline orchestrator.

Runs the full pipeline against a JobDescription:
  1. Parse JD (LLM/heuristic) -> skills + X-Ray queries
  2. X-Ray search (Serper) + GitHub API sourcing
  3. Fetch profiles (Exa/Crawl4AI/Camoufox)
  4. Normalize to 3D profile
  5. Waterfall contact resolution
  6. Score + embed + persist to Talent Lake

Runs as an asyncio background task by default; the Celery wrapper in
app.tasks.sourcing provides the production-grade variant.
"""

import asyncio
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.urls import (
    canonical_url,
    dedupe_keys,
    github_username,
    is_linkedin_non_profile,
    linkedin_slug,
)
from app.models import CandidateProfile, ContactInfo, JobCandidate, JobDescription
from app.services import (
    github_source,
    jd_parser,
    job_state,
    normalizer,
    prescreen,
    run_records,
    scorer,
    talent_pool,
    waterfall,
    xray,
)
from app.services.fetcher import open_shared_crawler, route_and_fetch_profile
from app.services.linkedin_profile import parse_profile_via_llm
from app.services.outreach_priority import compute_outreach_priority
from app.services.location import matches_location
from app.services.providers import people_search

logger = logging.getLogger(__name__)
settings = get_settings()


def _company_domain(candidate: dict[str, Any]) -> str | None:
    """Last-resort domain guess: strip the company name and append .com.

    Only used when Hunter's domain search comes up empty or its allowance is
    spent. It is right often enough to be worth trying ("Razorpay" ->
    razorpay.com) and wrong often enough that it must never be preferred over a
    real lookup ("Tata Consultancy Services" -> tcs.com, not
    tataconsultancyservices.com).
    """
    company = candidate.get("current_company")
    if not company:
        return None
    company = company.lower().replace(" ", "")
    if not company:
        return None
    return f"{company}.com"


def _record_key(record: dict[str, Any]) -> str | None:
    """The identity key for a discovery record, matching how the pool attaches.

    Mirrors `_dedupe_records` / `dedupe_keys`: a LinkedIn slug, else a GitHub
    username, else the canonical URL — so a record can be checked against the set
    of dedupe keys the internal-pool stage already linked.
    """
    url = record.get("url")
    canonical = canonical_url(url)
    if not canonical:
        return None
    slug = linkedin_slug(canonical)
    if slug:
        return f"li:{slug}"
    user = github_username(canonical)
    if user:
        return f"gh:{user}"
    return canonical


def _has_identity(candidate_obj: dict[str, Any]) -> bool:
    """True when there is enough here to be a person rather than a failed fetch.

    Either a real parsed name, or a strong identity key. The name check exists
    because the normalizer's last-resort value is the literal string
    ``"Unknown Candidate"`` (``normalizer.py``): useful as something to display,
    useless as a database row. The key check exists because a GitHub-sourced
    profile with no display name set is still a real, contactable person — the
    username identifies them.
    """
    name = (candidate_obj.get("full_name") or "").strip()
    if name and name.casefold() != "unknown candidate":
        return True
    return bool(dedupe_keys(candidate_obj))


# --------------------------------------------------------------------------
# Sourcing trail (#29)
# --------------------------------------------------------------------------
# "Against each profile sourced, I want to know very briefly what was involved
# in getting the profile." Three plain-language lines, built from facts the
# pipeline already computed: how they were searched for, how the profile body
# was fetched, and how (if at all) their email was found. Stored on the
# candidate's ``raw_data`` so the profile view can show it (#30). Kept short and
# human — this is for the user reading a card, not for machines.

#: Free vs paid, by fetcher source. A LinkedIn body comes through the paid Exa
#: fetch; GitHub and open-web crawls (crawl4ai) cost nothing; a people-provider
#: record was already paid for at discovery and carries no separate body fetch.
_FETCH_LABELS: dict[str, str] = {
    "EXA": "LinkedIn profile fetched via Exa (paid)",
    "EXA_SEARCH": "LinkedIn profile fetched via Exa (paid)",
    "LINKEDIN": "LinkedIn profile fetched via Exa (paid)",
    "CRAWL4AI": "public web page read for free",
    "GITHUB": "GitHub profile read for free",
    "CAMOUFOX": "public web page read for free",
}


def _build_sourcing_trail(
    record: dict[str, Any],
    fetcher_source: str,
    resolved: dict[str, Any],
) -> dict[str, Any]:
    """A brief, human-readable account of how one profile was obtained (#29).

    Returns a small dict with a ``search``, a ``fetch`` and a ``contact`` line
    plus the raw flags behind them, so the profile card can show "found on the
    free pass, read for free, email confirmed" without the reader needing to
    know what Exa or a waterfall is.
    """
    people_record = record.get("people_record")
    search_paid = bool(record.get("search_paid"))

    if people_record:
        search = "found via a people-data provider (paid)"
        fetch = "profile came pre-filled from the provider — no separate fetch"
    else:
        search = (
            "found by paid search after the free pass came up short"
            if search_paid
            else "found on the free search pass"
        )
        fetch = _FETCH_LABELS.get(fetcher_source, "profile fetched")

    status = resolved.get("status")
    if status == "RESOLVED":
        method = resolved.get("source_method") or ""
        verified = bool(resolved.get("verified"))
        if verified:
            contact = "email found and confirmed deliverable"
        elif method in ("REGEX", "GITHUB_COMMIT"):
            contact = "email taken from their own public profile"
        else:
            contact = "a likely email was guessed but not confirmed"
    else:
        contact = "no email found"

    return {
        "search": search,
        "fetch": fetch,
        "contact": contact,
        "search_paid": search_paid,
        "fetch_source": fetcher_source,
        "contact_method": resolved.get("source_method"),
        "contact_verified": bool(resolved.get("verified")),
    }


class Pipeline:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.enricher = waterfall.WaterfallEnricher(settings.hunter_api_key)
        self._progress_commits: dict[str, int] = {}
        # Counted so the run log says "18 candidates, 4 fetches failed" rather
        # than silently reporting a thin run as a complete one.
        self._fetch_failures = 0

    async def _set_progress(self, job: JobDescription, progress: int) -> None:
        """Update the job's progress so the /status endpoint sees live state.

        ``flush()`` alone is invisible to other sessions — the status endpoint
        reads from its own transaction. Committing here (throttled by progress
        bucket) lets the frontend show real movement instead of a frozen
        "QUEUED, 0%" bar. The background task owns its own session, so a
        mid-run commit is safe.

        The heartbeat rides along with the progress update rather than being a
        separate timer: it has to be written by the same code that is doing the
        work, or it would keep insisting the job is alive after that work stopped.
        """
        job.progress = progress
        job.heartbeat_at = job_state.utcnow()
        await self.session.flush()

        bucket = progress // 10
        last = self._progress_commits.get(job.id, -1)
        if progress >= 100 or progress in (5, 15, 35) or bucket != last:
            self._progress_commits[job.id] = bucket
            await self.session.commit()

    async def run(self, job_id: str) -> None:
        job = await self.session.get(JobDescription, job_id)
        if job is None:
            logger.error("job %s not found", job_id)
            return

        run = await run_records.start_run(self.session, job_id, trigger="MANUAL")
        try:
            # 1. Parse JD
            job.status = "PARSING"
            await self._set_progress(job, 5)
            parsed = await jd_parser.parse_job_description(job.raw_text)
            job.title = parsed.title
            job.parsed_skills = parsed.skills
            # A re-run may have had the recruiter edit the inferred skills on the
            # job page (removing wrong guesses). Those live in job.inferred_skills;
            # a fresh parse would clobber them, so prefer what is already on the
            # record and only seed from the parse when the job has none yet.
            if job.inferred_skills:
                parsed.inferred_skills = job.inferred_skills
            else:
                job.inferred_skills = parsed.inferred_skills
            # User-entered location wins; only fall back to the JD's own guess.
            if job.location_constraints:
                parsed.location_constraints = job.location_constraints
                parsed.location_strategy = jd_parser._location_strategy(job.location_constraints)
            else:
                job.location_constraints = parsed.location_constraints
            # Rebuild unconditionally: the queries first built inside
            # parse_job_description may predate the reconciled inferred_skills
            # and/or the user-entered location above, so assemble once here from
            # the final field set.
            parsed.xray_queries = jd_parser._build_boolean_queries(parsed)
            job.generated_xray_queries = parsed.xray_queries
            job.boolean_buckets = parsed.bucket_breakdown()
            await self.session.flush()

            # 2. Discover candidates
            job.status = "SOURCING"
            await self._set_progress(job, 15)

            # 2a. Internal pool first (4.1). Attach candidates already found and
            # profiled for free before spending anything on external discovery,
            # and lower the external target by what the pool supplied — but never
            # below the floor, so the pool keeps growing.
            pooled_keys, internal_count = await self._source_internal_pool(job, parsed)
            external_target = self._external_target(internal_count)

            # 2b. FREE PASS (#27/#28). Discover using only the free no-key search
            # engine and free sources — no paid SERP, no people-data providers.
            urls = await self._discover_candidates(
                parsed, min_target=external_target, paid=False
            )

            # 2c. Seen-URL ledger (4.10a). Drop anyone a previous run of THIS job
            # already discovered, so a re-run pays one index lookup per repeat
            # instead of a fetch + summary + embedding. The genuinely new URLs are
            # recorded against this run. Records with no usable URL are kept.
            urls, seen_skipped = await run_records.filter_unseen(
                self.session, job_id, urls, run_id=run.id
            )
            await self._set_progress(job, 35)

            # 3-6. Profile each candidate — skipping anyone the internal pool
            # already attached, so we don't pay to rediscover them.
            self._fetch_failures = 0
            cleared = await self._profile_candidates(
                job, parsed, urls, exclude_keys=pooled_keys
            )

            # 3b. ESCALATION GATE (#28). "Free results aren't good enough" means:
            # after the free pass is scored, fewer than the target number of
            # candidates have cleared the fit bar (internal_pool_min_fit). Only
            # then do we spend money — and only on the shortfall. The pool hits
            # already count toward the target, so a run that recycled enough good
            # people never escalates.
            good_enough = internal_count + cleared
            if good_enough < settings.linkedin_min_target:
                shortfall = settings.linkedin_min_target - good_enough
                logger.info(
                    "escalation: free pass produced %d of %d good candidates "
                    "(pool=%d, free=%d) — escalating to paid for the shortfall of %d",
                    good_enough,
                    settings.linkedin_min_target,
                    internal_count,
                    cleared,
                    shortfall,
                )
                paid_urls = await self._discover_candidates(
                    parsed, min_target=shortfall, paid=True
                )
                paid_urls, paid_seen_skipped = await run_records.filter_unseen(
                    self.session, job_id, paid_urls, run_id=run.id
                )
                seen_skipped += paid_seen_skipped
                cleared += await self._profile_candidates(
                    job, parsed, paid_urls, exclude_keys=pooled_keys
                )
                urls = [*urls, *paid_urls]

            if self._fetch_failures:
                logger.info(
                    "job %s: %d of %d discovered profiles produced no data and were skipped",
                    job_id,
                    self._fetch_failures,
                    len(urls),
                )
            await run_records.finalize_run(
                self.session,
                run,
                target=settings.linkedin_min_target,
                internal_pool_hits=internal_count,
                urls_seen=len(urls) + seen_skipped,
                queries_issued=len(parsed.xray_queries or []),
            )
            job.status = "COMPLETE"
            job.progress = 100
            job.heartbeat_at = None  # nothing is running any more
            await self.session.commit()
        except Exception as exc:
            logger.exception("pipeline failed for job %s", job_id)
            await self._record_failure(job_id, exc)

    async def _record_failure(self, job_id: str, exc: BaseException) -> None:
        """Write FAILED, and make sure it lands even if the session is poisoned.

        The old version set the fields on the live session and committed. That
        works only for failures that came from somewhere other than the database.
        When the error *was* a database error, the session is already in a failed
        transaction: every further statement raises, so the commit raised too, the
        exception escaped the handler, and the job sat in ``SOURCING`` forever —
        which the trigger endpoint then answered with 409 on every retry. The one
        failure mode most likely to need reporting was the one that could not be
        reported.

        So: roll back first, and if the session still refuses, open a brand new
        one. The failure state matters more than the session it arrives on.
        """
        message = str(exc)[:2000] or exc.__class__.__name__
        try:
            await self.session.rollback()
            job = await self.session.get(JobDescription, job_id)
            if job is None:
                return
            job.status = "FAILED"
            job.error_message = message
            job.heartbeat_at = None
            await self.session.commit()
            return
        except Exception:
            logger.exception("could not record failure on the pipeline session for job %s", job_id)

        # Last resort: a connection of our own. If this also fails there is
        # nothing further to try, and the stale heartbeat is what saves the job —
        # it lets the user press Run again instead of being locked out by a 409.
        try:
            from app.core.database import SessionLocal

            async with SessionLocal() as fresh:
                job = await fresh.get(JobDescription, job_id)
                if job is None:
                    return
                job.status = "FAILED"
                job.error_message = message
                job.heartbeat_at = None
                await fresh.commit()
        except Exception:
            logger.exception("could not record failure for job %s at all", job_id)

    async def _source_internal_pool(
        self, job: JobDescription, parsed: jd_parser.ParsedJob
    ) -> tuple[set[str], int]:
        """Attach already-known, already-profiled candidates for free (4.1).

        The Talent Lake used to be write-only: every run rediscovered — and paid
        again for — people already sitting in the database with a complete profile
        and embedding. This reads it first. The job's skill matrix is embedded
        once (reusing the cached vector when the fingerprint matches), the stored
        candidates are ranked by cosine distance to it entirely in the database,
        and each hit is re-scored against *this* job with the stored embedding, at
        no API cost. Qualifying candidates are linked with
        ``source_channel="INTERNAL_POOL"`` so the UI can show they were recycled
        rather than freshly found.

        Returns ``(dedupe_keys_attached, count)`` so the caller can lower the
        external target and skip re-profiling these same people. When the internal
        pool is disabled, or the query embedding is only the hash fallback (so
        cosine ranking would be noise), returns ``(set(), 0)``.
        """
        if not settings.internal_pool_enabled:
            return set(), 0

        skills_text = " ".join(s for g in parsed.skills.values() for s in g)
        if not skills_text.strip():
            return set(), 0
        jd_embedding, jd_semantic = await self._jd_embedding(job, skills_text)
        if not jd_semantic:
            # Without a real JD embedding, cosine ranking over the pool is noise;
            # a fresh run should just discover externally rather than recycle at
            # random. (Keyword-only pool search is deferred — see 4.1 notes.)
            return set(), 0

        # Rank stored candidates by similarity, semantic rows only (D6 / 2.1),
        # filtered before the limit (2.4). Exclude anyone already linked to this
        # job from a previous run.
        already_linked = select(JobCandidate.candidate_id).where(
            JobCandidate.job_id == job.id
        )
        stmt = (
            select(CandidateProfile)
            .where(CandidateProfile.embedding_is_semantic.is_(True))
            .where(CandidateProfile.id.not_in(already_linked))
            .order_by(CandidateProfile.embedding.cosine_distance(jd_embedding))
            .limit(settings.internal_pool_max)
        )
        candidates = (await self.session.execute(stmt)).scalars().all()

        attached: set[str] = set()
        for profile in candidates:
            if not matches_location(profile.location, parsed.location_constraints):
                continue
            embedding = list(profile.embedding) if profile.embedding is not None else []
            fit = scorer.compute_fit_score_semantic(
                parsed.skills,
                scorer.build_candidate_text(
                    {
                        "full_name": profile.full_name,
                        "headline": profile.headline,
                        "current_company": profile.current_company,
                        "raw_bio": profile.raw_bio,
                        "linkedin_profile": (profile.raw_data or {}).get(
                            "linkedin_profile", {}
                        ),
                    }
                ),
                jd_embedding,
                embedding,
                semantic=True,
                required_seniority=parsed.seniority,
                required_years=parsed.years_experience,
            )
            if fit < settings.internal_pool_min_fit:
                continue
            await self._link_job(job, profile, "INTERNAL_POOL", fit)
            if profile.dedupe_key:
                attached.add(profile.dedupe_key)

        if attached:
            logger.info(
                "internal pool: %d candidates attached for free (of %d ranked)",
                len(attached),
                len(candidates),
            )
        await self.session.flush()
        return attached, len(attached)

    def _external_target(self, internal_count: int) -> int:
        """How many LinkedIn candidates external discovery should still aim for.

        ``linkedin_min_target`` is the target for the *job*, not for the SERP: a
        run that already has 12 good people from the pool needs the external
        providers to find 8 more, not 20. But a floor
        (``internal_pool_external_floor`` of the base target) is always kept, so a
        mature pool can never drive fresh discovery to zero and stall the pool's
        own growth.
        """
        base = settings.linkedin_min_target
        floor = int(base * settings.internal_pool_external_floor)
        return max(base - internal_count, floor)

    async def _discover_candidates(
        self,
        parsed: jd_parser.ParsedJob,
        *,
        min_target: int | None = None,
        paid: bool = False,
    ) -> list[dict[str, Any]]:
        """LinkedIn-first discovery with GitHub/open-web fallback.

        Free-first (#27/#28). The default pass (``paid=False``) uses only the
        free no-key search engine and free sources: free-engine X-Ray discovery
        plus GitHub and open-web results that crawl4ai can fetch for nothing. The
        paid people-data providers (Apollo/PDL/Coresignal) are held back.

        The escalation pass (``paid=True``), run by ``run()`` only when the free
        pass comes up short, unlocks the paid SERP engines (Serper/Exa) and the
        people-data providers.

        Phase 1 — LinkedIn primary: LinkedIn-scoped X-Ray queries + (paid only)
        people-data providers that return LinkedIn-sourced profiles.
        Phase 2 — Fallback: only if LinkedIn yields fewer than ``min_target``
        unique candidates, add GitHub search and open-web X-Ray results to top up
        the pool. ``min_target`` defaults to ``settings.linkedin_min_target`` but
        is lowered by the internal-pool yield (4.1).
        """
        target = settings.linkedin_min_target if min_target is None else min_target
        skills = [s for group in parsed.skills.values() for s in group]
        if not skills:
            skills = parsed.keywords

        # --- Phase 1: LinkedIn-first ---
        # Two-tier cascade (silent-exclusion fix): Tier 1 is city-scoped;
        # Tier 2 drops the city and injects country negatives to catch
        # candidates whose profiles lack a specific city name. Tier 2 only
        # runs when Tier 1 comes up short.
        linkedin_xray = await xray.run_xray_queries(
            parsed.xray_queries,
            scope="linkedin",
            limit=settings.linkedin_xray_queries,
            paid=paid,
        )
        if len(linkedin_xray) < target and parsed.xray_queries_tier2:
            logger.info(
                "discovery: Tier-1 LinkedIn short (%d < %d) — running Tier-2 catch-all",
                len(linkedin_xray),
                target,
            )
            tier2 = await xray.run_xray_queries(
                parsed.xray_queries_tier2,
                scope="linkedin",
                limit=settings.fallback_xray_queries,
                paid=paid,
            )
            linkedin_xray = self._dedupe_records([*linkedin_xray, *tier2])

        # People-data providers return direct LinkedIn-sourced candidates
        # (name, headline, company, sometimes email) without touching the
        # LinkedIn login wall. They bill per call, so the free pass skips them
        # entirely — they are part of the paid escalation tier (#28).
        people_results: list[dict[str, Any]] = []
        seen_people: set[str] = set()
        if paid:
            # A4: one query per skill *group*, not one blob of the first six
            # skills. `" ".join(skills[:6])` sent six technologies as one keyword
            # string, which asks the provider for someone who matches all six at
            # once — a description of almost nobody — and spent the whole per-run
            # limit finding out. The groups come from the JD's own skill matrix,
            # where interchangeable skills already sit together, so each query
            # describes a real person.
            queries = self._people_queries(parsed, skills)
            per_query = max(settings.people_max_results // max(len(queries), 1), 5)
            for keyword in queries:
                try:
                    people = await people_search(
                        keyword,
                        location=parsed.location_constraints,
                        limit=per_query,
                    )
                except Exception as exc:  # pragma: no cover - provider degrades gracefully
                    logger.warning("people-provider sourcing failed for %r: %s", keyword, exc)
                    continue
                new = 0
                for p in people:
                    url = p.get("linkedin_url") or p.get("source_url")
                    key = canonical_url(url) or ""
                    if key and key in seen_people:
                        continue
                    if key:
                        seen_people.add(key)
                    people_results.append(
                        {
                            "url": url,
                            "source": p.get("source", "PEOPLE"),
                            "people_record": p,
                        }
                    )
                    new += 1
                logger.info(
                    "people[%r]: %d results, %d new", keyword[:80], len(people), new
                )
                if len(people_results) >= settings.people_max_results:
                    break
            people_results = people_results[: settings.people_max_results]

        linkedin_records = self._dedupe_records([*linkedin_xray, *people_results])
        logger.info("discovery: %d LinkedIn candidates (target %d)", len(linkedin_records), target)

        # --- Phase 2: Fallback only when LinkedIn comes up short ---
        fallback_records: list[dict[str, Any]] = []
        if len(linkedin_records) < target:
            shortfall = target - len(linkedin_records)
            logger.info(
                "discovery: LinkedIn under target (%d < %d) — topping up from GitHub + open web",
                len(linkedin_records),
                target,
            )

            gh_results: list[dict[str, Any]] = []
            for gh_query in github_source.build_github_queries(skills, parsed.location_constraints):
                for user in await github_source.search_users(gh_query):
                    if user.get("type", "").lower() != "user":
                        continue
                    # GitHub search items expose a `location` string — drop
                    # users who are verifiably outside the required country.
                    if not matches_location(user.get("location"), parsed.location_constraints):
                        continue
                    gh_results.append(
                        {
                            "url": user.get("html_url"),
                            "source": "GITHUB",
                            "github_profile": user,
                        }
                    )
                    if len(gh_results) >= shortfall:
                        break
                if len(gh_results) >= shortfall:
                    break

            open_web = await xray.run_xray_queries(
                parsed.xray_queries,
                scope="open",
                limit=settings.fallback_xray_queries,
                paid=paid,
            )
            fallback_records = self._dedupe_records([*gh_results, *open_web])

        merged = [*linkedin_records, *fallback_records]
        # Sourcing trail (#29): stamp every record with the tier it came from, so
        # the profile card can later say "found on the free pass" vs "found only
        # after escalating to paid search". The flag is the pass this discovery
        # ran under, not a per-provider fact — the same record shape is used by
        # both passes, and this is the one bit that distinguishes them.
        for record in merged:
            record["search_paid"] = paid
        logger.info("discovery: %d unique candidates (linkedin=%d fallback=%d)", len(merged), len(linkedin_records), len(fallback_records))
        return merged

    @staticmethod
    def _people_queries(parsed: jd_parser.ParsedJob, skills: list[str]) -> list[str]:
        """Keyword strings for the people providers, one per skill cluster (A4).

        The role title leads each one, because a people provider matches on job
        title far better than on a pile of technologies. Two or three skills from
        one cluster follow: enough to make the query specific, few enough that a
        real person can satisfy it. Capped at four queries — the per-run people
        limit is 25, so more than four leaves too few slots each to be worth a
        request.
        """
        title = (parsed.title or "").strip()
        clusters: list[list[str]] = [
            [s for s in group if s][:3] for group in (parsed.skills or {}).values()
        ]
        clusters = [c for c in clusters if c][:4]
        if not clusters and skills:
            # No skill matrix (a thin JD, or keywords only) — pair skills up so at
            # least the queries stay narrow enough to describe someone.
            clusters = [skills[i : i + 2] for i in range(0, min(len(skills), 6), 2)]

        queries: list[str] = []
        for cluster in clusters:
            parts = [title, *cluster] if title else list(cluster)
            query = " ".join(p for p in parts if p).strip()
            if query and query not in queries:
                queries.append(query)
        if not queries and title:
            queries.append(title)
        return queries or [" ".join(skills[:3])]

    @staticmethod
    def _dedupe_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Collapse records pointing at the same profile.

        Deduping on the raw URL string missed the four shapes the same LinkedIn
        profile arrives in (`/in/jane-doe`, with a trailing slash, with
        `?originalSubdomain=in`, with `www.`), so one person was fetched, enriched
        and verified four times over. Keyed on the LinkedIn slug or GitHub username
        where there is one, and the canonical URL otherwise.
        """
        seen: set[str] = set()
        merged: list[dict[str, Any]] = []
        for item in records:
            url = item.get("url")
            canonical = canonical_url(url)
            if not canonical:
                continue
            # A LinkedIn post/job/company page is content, not a person: dropping
            # it here keeps it out of every downstream step (fetch, normalise,
            # insert). One such record ("Mrinal K.'s Post") had its whole post
            # body land in the location field and crashed the run on insert.
            if is_linkedin_non_profile(canonical):
                continue
            slug = linkedin_slug(canonical)
            user = github_username(canonical)
            if slug:
                key = f"li:{slug}"
            elif user:
                key = f"gh:{user}"
            else:
                key = canonical
            if key in seen:
                continue
            seen.add(key)
            # Downstream (fetching, the seen-URL ledger, upsert) all work from the
            # canonical form, so normalise it here once rather than at each use.
            item["url"] = canonical
            merged.append(item)
        return merged


    async def _profile_candidates(
        self,
        job: JobDescription,
        parsed: jd_parser.ParsedJob,
        records: list[dict[str, Any]],
        *,
        exclude_keys: set[str] | None = None,
    ) -> int:
        """Profile discovered candidates; return how many cleared the fit bar.

        The return value (candidates whose fit score reached
        ``settings.internal_pool_min_fit``) is what the free-first escalation gate
        in ``run()`` reads to decide whether the free pass was good enough (#28).
        """
        # Drop anyone the internal-pool stage already attached (4.1), so a person
        # found for free is not then rediscovered and paid for. Records are keyed
        # the same way the pool attaches them — LinkedIn slug / GitHub username /
        # canonical URL — via `_dedupe_records`, which already ran on `records`.
        if exclude_keys:
            records = [r for r in records if _record_key(r) not in exclude_keys]
        skills_text = " ".join(s for g in parsed.skills.values() for s in g)
        # JD-side embedding — computed once and stored on the job row (C4). The
        # skill matrix does not change between runs of the same job, so rebuilding
        # this vector every run was one identical paid embedding call each time.
        jd_embedding, jd_semantic = await self._jd_embedding(job, skills_text)

        # Pre-screen on the free SERP data before spending anything (B1 + B2).
        # Title and snippet already contain the name, the headline and usually the
        # location, and that decides most of the relevance question. This used to
        # be ignored entirely: every discovered URL got a paid fetch, a contact
        # waterfall, an LLM summary and an embedding, and the fit score was
        # computed at step 6 of 8 — after all of it. Nothing is dropped here, only
        # ordered, so the per-run ceiling below spends its budget on the best
        # candidates first.
        screened = prescreen.shortlist(
            records,
            parsed.skills,
            parsed.location_constraints,
            min_score=settings.prescreen_min_score,
            location_filter=settings.prescreen_location_filter,
        )
        records = screened.records
        logger.info("prescreen: %s", screened.summary())

        # C5: load the skill cards once for the whole run and pass them into every
        # classify call, instead of `classify_profile` re-running `SELECT * FROM
        # skill_cards` for each of up to sixty candidates against a table that does
        # not change mid-run.
        cards = await talent_pool.ensure_default_cards(self.session)

        # Per-run ceiling (B4). Without it, raising xray_max_results to 100 turns
        # a cheap run into an expensive one — ten times the URLs, ten times the
        # fetches. Two separate allowances because a people-provider record is
        # already structured data and a GitHub record is one cheap REST call;
        # neither should consume the paid-fetch budget.
        candidate_cap = max(settings.max_candidates_per_run, 1)
        fetch_cap = max(settings.max_paid_fetches_per_run, 1)
        concurrency = max(settings.pipeline_concurrency, 1)
        paid_fetches = 0
        profiled = 0
        cleared = 0
        skipped_by_budget = 0

        total = min(len(records), candidate_cap)
        # A5: enrich every GitHub hit in one GraphQL request instead of one REST
        # call each, before the loop starts. Only the records the ceiling can
        # actually reach are included, so a run that will profile 60 of 400 does
        # not enrich all 400.
        gh_profiles = await self._batch_github_profiles(records[:candidate_cap])

        # Candidates are enriched in waves (Phase 1.1/1.2). The per-candidate work
        # — a profile fetch, a contact waterfall, an embedding, a summary — is
        # almost all network wait, so a serial loop left the run mostly idle. Each
        # wave does that network-bound work concurrently, then writes the wave's
        # rows to the database one at a time: the async session is a single
        # connection and is not safe to share across concurrent tasks.
        #
        # C2: one headless browser is opened for the whole run and reused by every
        # open-web fetch, instead of each fetch starting its own. When Crawl4AI is
        # not installed this yields None and each fetch falls back to its own path.
        idx = 0
        n = len(records)
        async with open_shared_crawler() as crawler:
            while idx < n and profiled < candidate_cap:
                wave_limit = min(concurrency, candidate_cap - profiled)
                wave: list[dict[str, Any]] = []
                while idx < n and len(wave) < wave_limit:
                    record = records[idx]
                    wants_paid_fetch = prescreen.needs_paid_fetch(record)
                    if wants_paid_fetch and paid_fetches >= fetch_cap:
                        # The fetch allowance is spent. Keep scanning rather than
                        # stopping: records behind this one may be people-provider
                        # or GitHub records, which cost nothing from this budget.
                        skipped_by_budget += 1
                        idx += 1
                        continue
                    if wants_paid_fetch:
                        # Count the attempt now, before the wave launches, exactly
                        # as the serial version counted it before the fetch
                        # returned: the credit is spent on the request, not on its
                        # success.
                        paid_fetches += 1
                    wave.append(record)
                    idx += 1

                if not wave:
                    continue

                prepared = await asyncio.gather(
                    *(
                        self._prepare_candidate(r, parsed, gh_profiles, crawler)
                        for r in wave
                    )
                )
                surviving = [p for p in prepared if p is not None]
                if not surviving:
                    await self._set_progress(
                        job, min(35 + int(idx / max(total, 1) * 60), 99)
                    )
                    continue

                # C3: embed the whole wave in one request instead of one call per
                # candidate. Summaries are separate LLM chat calls that cannot
                # batch, but they can run concurrently.
                embeddings = await scorer.build_embeddings_with_flag(
                    [p["embed_text"] for p in surviving]
                )
                summaries = await asyncio.gather(
                    *(
                        scorer.generate_summary(
                            p["embed_text"],
                            p["candidate_obj"]["full_name"],
                        )
                        for p in surviving
                    )
                )
                # Score first (needed for the rationale), then generate the
                # client-ready rationale for each survivor concurrently. Without
                # this the fit_rationale column was never written, so the drawer
                # always showed an empty "—".
                fit_scores = [
                    scorer.compute_fit_score_semantic(
                        parsed.skills,
                        prep["embed_text"] or skills_text,
                        jd_embedding,
                        cand_embedding,
                        semantic=jd_semantic and cand_semantic,
                        required_seniority=parsed.seniority,
                        required_years=parsed.years_experience,
                    )
                    for prep, (cand_embedding, cand_semantic) in zip(
                        surviving, embeddings
                    )
                ]
                rationales = await asyncio.gather(
                    *(
                        scorer.generate_rationale(
                            prep["embed_text"],
                            prep["candidate_obj"]["full_name"],
                            parsed.skills,
                            fit_score,
                        )
                        for prep, fit_score in zip(surviving, fit_scores)
                    )
                )
                # Rich, JD-aware briefing for the profile drawer (overview,
                # strengths, skills to verify, screening questions). Generated
                # alongside the summary/rationale so opening a candidate needs no
                # extra LLM round trip; falls back to None (UI shows the summary).
                briefings = await asyncio.gather(
                    *(
                        scorer.generate_briefing(
                            prep["embed_text"],
                            prep["candidate_obj"]["full_name"],
                            parsed.skills,
                            fit_score,
                            job_title=job.title,
                            seniority=parsed.seniority,
                        )
                        for prep, fit_score in zip(surviving, fit_scores)
                    )
                )

                # Serial database writes — one connection, one task at a time.
                for (
                    prep,
                    (cand_embedding, cand_semantic),
                    summary,
                    fit_score,
                    rationale,
                    briefing,
                ) in zip(
                    surviving,
                    embeddings,
                    summaries,
                    fit_scores,
                    rationales,
                    briefings,
                ):
                    candidate_obj = prep["candidate_obj"]
                    profile = await self._upsert_candidate(candidate_obj)
                    profile.fit_score = fit_score
                    profile.ai_summary = summary
                    profile.fit_rationale = rationale
                    profile.ai_briefing = briefing
                    profile.embedding = cand_embedding
                    profile.embedding_is_semantic = cand_semantic
                    # Sourcing trail (#29): record briefly how this profile was
                    # obtained, on the JSONB blob the profile view reads (#30).
                    # A dict-copy reassignment, not in-place mutation, because
                    # SQLAlchemy does not track mutations inside a JSONB dict.
                    li_profile = candidate_obj.get("linkedin_profile") or {}
                    profile.raw_data = {
                        **(profile.raw_data or {}),
                        "sourcing_trail": prep["sourcing_trail"],
                        # Who to reach out to next: a 0-100 receptiveness score
                        # plus tier + reason, derived from the parsed profile
                        # (open-to-work banner, tenure, cadence, gaps). Stored
                        # here so the profile view shows it without recomputing.
                        "outreach_priority": compute_outreach_priority(li_profile),
                    }
                    await talent_pool.classify_profile(
                        self.session, profile, cards=cards
                    )
                    if prep["resolved"].get("status") == "RESOLVED":
                        await self._upsert_contact(profile, prep["resolved"])
                    await self._link_job(job, profile, prep["source"], fit_score)
                    profiled += 1
                    if fit_score >= settings.internal_pool_min_fit:
                        cleared += 1

                await self._set_progress(
                    job, min(35 + int(idx / max(total, 1) * 60), 99)
                )

        # Records the candidate ceiling never reached — the loop stops the moment
        # `profiled` hits the cap, so everything past `idx` is a discovered profile
        # left unprofiled on purpose, exactly like the ones the paid-fetch budget
        # turned away above.
        skipped_by_budget += n - idx

        if skipped_by_budget:
            # Said out loud, because a run that stopped early on purpose and a run
            # that found nothing look identical from the outside otherwise.
            logger.info(
                "run budget reached: %d candidates profiled, %d paid fetches used, "
                "%d discovered profiles left unprofiled",
                profiled,
                paid_fetches,
                skipped_by_budget,
            )
        return cleared

    async def _jd_embedding(
        self, job: JobDescription, skills_text: str
    ) -> tuple[list[float], bool]:
        """Return the JD skill-matrix embedding, reusing the stored one if valid (C4).

        A run reuses ``job.skills_embedding`` only when its fingerprint still
        matches the current skills text — a re-parse that changed the matrix
        rebuilds it. Only *semantic* (real API) vectors are cached: the hashing
        fallback is deterministic and free to recompute, and caching it as
        semantic would let a run that briefly had no API key poison every later
        run's fit scores with noise vectors.
        """
        fingerprint = scorer.skills_fingerprint(skills_text)
        stored = job.skills_embedding
        if stored is not None and job.skills_fingerprint == fingerprint:
            return list(stored), True
        vec, semantic = await scorer.build_embedding_with_flag(skills_text)
        if semantic:
            job.skills_embedding = vec
            job.skills_fingerprint = fingerprint
            await self.session.flush()
        return vec, semantic

    async def _prepare_candidate(
        self,
        record: dict[str, Any],
        parsed: jd_parser.ParsedJob,
        gh_profiles: dict[str, dict[str, Any]],
        crawler: Any | None = None,
    ) -> dict[str, Any] | None:
        """Do the network-bound work for one candidate; return None to skip it.

        Everything here is read-only against the database and safe to run
        concurrently with other candidates in the same wave: fetch the profile,
        normalise it, apply the identity and location gates, and run the contact
        waterfall. The database writes that follow are done serially by the
        caller. Paid-fetch budget is accounted by the caller before this runs, so
        this never touches the run's counters except the failure tally.
        """
        url = record["url"]
        source = record.get("source", "UNKNOWN")
        github_profile = record.get("github_profile")
        people_record = record.get("people_record")

        if people_record:
            # Structured data from a people provider — skip refetch. It carries a
            # name and a headline even when `raw_bio` is empty, so an empty bio is
            # not a failed fetch.
            raw_content = people_record.get("raw_bio") or ""
            fetcher_source = people_record.get("source", source)
            fetch_ok = True
        elif github_profile:
            enriched_profile = await self._enrich_github_profile(
                github_profile, batch=gh_profiles
            )
            raw_content = enriched_profile.get("bio") or ""
            fetcher_source = "GITHUB"
            github_profile = enriched_profile
            # The GitHub payload has login, name and company; an empty `bio` is
            # common and perfectly usable.
            fetch_ok = True
        else:
            fetched = await route_and_fetch_profile(url, record, crawler=crawler)
            raw_content = fetched.get("content", "")
            fetcher_source = fetched.get("source", source)
            fetch_ok = bool(fetched.get("ok"))

        if not fetch_ok:
            # Nothing came back. Continuing from here used to cost a contact
            # waterfall, an LLM summary and an embedding on an empty string, and
            # then wrote a row called "Unknown Candidate" into the pool. A failed
            # fetch is an infrastructure event, not a person; it is logged and
            # skipped.
            self._fetch_failures += 1
            logger.warning(
                "fetch produced nothing for %s (source %s) — skipping, not a candidate",
                url,
                fetcher_source,
            )
            return None

        # Structured-profile parity (#31). LinkedIn text is parsed from its fixed
        # markdown shape inside the normalizer; every other source (crawl4ai,
        # open-web, camoufox) has no such shape, so without this its profile card
        # would show a name and nothing else while a paid LinkedIn hit for the
        # same person shows skills and experience. The LLM extractor gives the
        # free text the same structured fields. Skipped for LinkedIn (parsed
        # differently) and when there is no text to parse.
        structured_profile: dict[str, Any] | None = None
        if (
            raw_content.strip()
            and not normalizer.is_linkedin_source(
                source=fetcher_source, url=url, people_record=people_record
            )
        ):
            structured_profile = await parse_profile_via_llm(raw_content)

        candidate_obj = normalizer.normalize_candidate(
            raw_content=raw_content,
            source=fetcher_source,
            url=url,
            github_profile=github_profile,
            people_record=people_record,
            structured_profile=structured_profile,
        )

        # A row with no name is not a candidate. The normalizer falls back to the
        # literal string "Unknown Candidate" when every name source is empty, which
        # is honest as a display value but must not become a database row: it has
        # no identity key, so it cannot dedupe, and every such run would add
        # another one.
        if not _has_identity(candidate_obj):
            self._fetch_failures += 1
            logger.warning(
                "no usable identity parsed from %s (source %s) — skipping",
                url,
                fetcher_source,
            )
            return None

        # Hard location filter, on the now-known location. The pre-screen already
        # demoted records whose snippet pointed at another country (B2), which is
        # where the saving is; this remains as the check on real data. Candidates
        # with an unknown location are kept, since dropping them could empty the
        # pool on thin data.
        if not matches_location(candidate_obj.get("location"), parsed.location_constraints):
            logger.info(
                "skipping %r — location %r does not match constraint %r",
                candidate_obj.get("full_name"),
                candidate_obj.get("location"),
                parsed.location_constraints,
            )
            return None

        resolved = await self.enricher.execute_waterfall(
            bio_text=candidate_obj["raw_bio"] or "",
            github_username=candidate_obj.get("github_username"),
            full_name=candidate_obj["full_name"],
            company_domain=_company_domain(candidate_obj),
            company_name=candidate_obj.get("current_company"),
        )

        embed_text = scorer.build_candidate_text(candidate_obj)
        return {
            "source": source,
            "candidate_obj": candidate_obj,
            "resolved": resolved,
            "embed_text": embed_text,
            "sourcing_trail": _build_sourcing_trail(
                record, fetcher_source, resolved
            ),
        }

    @staticmethod
    async def _batch_github_profiles(
        records: list[dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        """Pre-fetch the full profile for every GitHub record in one request (A5).

        Returns login -> enriched payload for the ones GitHub resolved. Logins it
        has nothing for are simply absent, and the caller keeps the search record.
        """
        logins = [
            login
            for record in records
            if isinstance(record.get("github_profile"), dict)
            for login in [record["github_profile"].get("login")]
            if login
        ]
        if not logins:
            return {}
        try:
            return await github_source.fetch_users(logins)
        except Exception as exc:  # pragma: no cover - degrades to per-user REST
            logger.warning("batched github enrichment failed: %s", exc)
            return {}

    async def _enrich_github_profile(
        self,
        search_item: dict[str, Any],
        *,
        batch: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Fetch the full GitHub user profile so real name/bio/company load.

        The search API returns only login/html_url — the enriched payload (name,
        bio, company, location, blog) is what stops candidates appearing as raw
        usernames. ``batch`` is the result of one GraphQL request covering every
        GitHub record in the run (A5); the per-user REST call remains as the
        fallback for anything the batch did not cover.
        """
        username = search_item.get("login")
        if not username:
            return search_item
        full = (batch or {}).get(username)
        if full is None:
            full = await github_source.fetch_user(username)
        if full:
            # Prefer search-item fields, but name/bio come from the full profile.
            full.setdefault("html_url", search_item.get("html_url"))
            return full
        return search_item

    async def _upsert_candidate(self, candidate_obj: dict[str, Any]) -> CandidateProfile:
        """Find this person's existing row, or insert a new one.

        Matching only ever happens on ``dedupe_key`` — a LinkedIn slug, a GitHub
        username or a found email address. The previous version fell back to
        ``full_name == X AND github_url IS NULL`` when there was no LinkedIn URL,
        which merged two different people who happened to share a name, each
        overwriting the other's bio. A candidate with no strong key now gets a new
        row instead: a duplicate row is a cosmetic problem the user can merge,
        whereas two people fused into one record loses data silently.
        """
        keys = dedupe_keys(candidate_obj)
        # Canonical form before storing, so the same profile found via a different
        # URL shape tomorrow matches this row rather than inserting beside it.
        candidate_obj["linkedin_url"] = canonical_url(candidate_obj.get("linkedin_url"))
        candidate_obj["github_url"] = canonical_url(candidate_obj.get("github_url"))
        candidate_obj["dedupe_key"] = keys[0] if keys else None

        profile: CandidateProfile | None = None
        for key in keys:
            # Each key in turn, not just the strongest: someone stored under
            # "gh:rahuls" last week arrives today with a LinkedIn URL, so their
            # strongest key is now "li:..." and would match nothing.
            result = await self.session.execute(
                select(CandidateProfile).where(CandidateProfile.dedupe_key == key)
            )
            profile = result.scalars().first()
            if profile is not None:
                break
        if profile is None:
            column_names = set(CandidateProfile.__table__.columns.keys())
            raw_meta = {
                k: v
                for k, v in candidate_obj.items()
                if k not in column_names and k != "raw_data"
            }
            init_kwargs = {
                k: v for k, v in candidate_obj.items() if k in column_names
            }
            init_kwargs["raw_data"] = raw_meta
            profile = CandidateProfile(**init_kwargs)
            self.session.add(profile)
            await self.session.flush()
        else:
            profile.raw_bio = candidate_obj.get("raw_bio") or profile.raw_bio
            # A profile first seen via GitHub and later found on LinkedIn (or the
            # reverse) should gain the second URL rather than keep half an identity.
            profile.linkedin_url = profile.linkedin_url or candidate_obj.get("linkedin_url")
            profile.github_url = profile.github_url or candidate_obj.get("github_url")
            # Promote to the strongest key now available. Safe against the unique
            # constraint: the loop above searched every key ahead of the one that
            # matched and found nothing, so keys[0] is unoccupied.
            if keys and profile.dedupe_key != keys[0]:
                profile.dedupe_key = keys[0]
        return profile


    async def _upsert_contact(self, profile: CandidateProfile, resolved: dict[str, Any]) -> None:
        existing = await self.session.execute(
            select(ContactInfo).where(
                ContactInfo.candidate_id == profile.id,
                ContactInfo.email == resolved["email"],
            )
        )
        if existing.scalars().first():
            return
        # `verified` comes from the waterfall, which knows *why* it believes the
        # address. Re-deriving it from the confidence number here would put the
        # decision in two places and let them disagree; the older form
        # (`confidence >= 0.9`) is kept only as a fallback for callers that
        # predate the flag.
        verified = bool(
            resolved.get("verified", resolved["confidence"] >= waterfall.VERIFIED_THRESHOLD)
        )
        self.session.add(
            ContactInfo(
                candidate_id=profile.id,
                email=resolved["email"],
                source_method=resolved["source_method"],
                is_verified=verified,
                confidence_score=resolved["confidence"],
                gravatar_avatar_url=resolved.get("gravatar_url"),
            )
        )
        await self.session.flush()

    async def _link_job(
        self, job: JobDescription, profile: CandidateProfile, source: str, fit_score: float
    ) -> None:
        existing = await self.session.execute(
            select(JobCandidate).where(
                JobCandidate.job_id == job.id,
                JobCandidate.candidate_id == profile.id,
            )
        )
        if existing.scalars().first():
            return
        self.session.add(
            JobCandidate(
                job_id=job.id,
                candidate_id=profile.id,
                source_channel=source,
                status="PROFILED" if source != "UNKNOWN" else "DISCOVERED",
                fit_score=fit_score,
            )
        )
        await self.session.flush()


async def run_pipeline(session: AsyncSession, job_id: str) -> None:
    await Pipeline(session).run(job_id)
