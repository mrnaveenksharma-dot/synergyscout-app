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

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import CandidateProfile, ContactInfo, JobCandidate, JobDescription
from app.services import github_source, jd_parser, normalizer, scorer, talent_pool, waterfall, xray
from app.services.fetcher import route_and_fetch_profile
from app.services.location import matches_location
from app.services.providers import people_search

logger = logging.getLogger(__name__)
settings = get_settings()


def _company_domain(candidate: dict[str, Any]) -> str | None:
    """Derive a company domain guess from headline/company for Hunter step."""
    company = candidate.get("current_company")
    if not company:
        return None
    company = company.lower().replace(" ", "")
    if not company:
        return None
    return f"{company}.com"


class Pipeline:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.enricher = waterfall.WaterfallEnricher(settings.hunter_api_key)
        self._progress_commits: dict[int, int] = {}

    async def _set_progress(self, job: JobDescription, progress: int) -> None:
        """Update the job's progress so the /status endpoint sees live state.

        ``flush()`` alone is invisible to other sessions — the status endpoint
        reads from its own transaction. Committing here (throttled by progress
        bucket) lets the frontend show real movement instead of a frozen
        "QUEUED, 0%" bar. The background task owns its own session, so a
        mid-run commit is safe.
        """
        job.progress = progress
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

        try:
            # 1. Parse JD
            job.status = "PARSING"
            await self._set_progress(job, 5)
            parsed = await jd_parser.parse_job_description(job.raw_text)
            job.title = parsed.title
            job.parsed_skills = parsed.skills
            # User-entered location wins; only fall back to the JD's own guess.
            if job.location_constraints:
                parsed.location_constraints = job.location_constraints
                parsed.location_strategy = jd_parser._location_strategy(job.location_constraints)
                parsed.xray_queries = jd_parser._build_boolean_queries(parsed)
            else:
                job.location_constraints = parsed.location_constraints
            job.generated_xray_queries = parsed.xray_queries
            job.boolean_buckets = parsed.bucket_breakdown()
            await self.session.flush()

            # 2. Discover candidates
            job.status = "SOURCING"
            await self._set_progress(job, 15)
            urls = await self._discover_candidates(parsed)
            await self._set_progress(job, 35)

            # 3-6. Profile each candidate
            await self._profile_candidates(job, parsed, urls)
            job.status = "COMPLETE"
            job.progress = 100
            await self.session.commit()
        except Exception as exc:
            logger.exception("pipeline failed for job %s", job_id)
            job.status = "FAILED"
            job.error_message = str(exc)[:2000]
            await self.session.commit()

    async def _discover_candidates(self, parsed: jd_parser.ParsedJob) -> list[dict[str, Any]]:
        """LinkedIn-first discovery with GitHub/open-web fallback.

        Phase 1 — LinkedIn primary: LinkedIn-scoped X-Ray queries + people-data
        providers (Apollo/PDL/Coresignal) that return LinkedIn-sourced profiles.
        Phase 2 — Fallback: only if LinkedIn yields fewer than
        ``settings.linkedin_min_target`` unique candidates, add GitHub search and
        open-web X-Ray results to top up the pool.
        """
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
        )
        if len(linkedin_xray) < settings.linkedin_min_target and parsed.xray_queries_tier2:
            logger.info(
                "discovery: Tier-1 LinkedIn short (%d < %d) — running Tier-2 catch-all",
                len(linkedin_xray),
                settings.linkedin_min_target,
            )
            tier2 = await xray.run_xray_queries(
                parsed.xray_queries_tier2,
                scope="linkedin",
                limit=settings.fallback_xray_queries,
            )
            linkedin_xray = self._dedupe_records([*linkedin_xray, *tier2])

        # People-data providers return direct LinkedIn-sourced candidates
        # (name, headline, company, sometimes email) without touching the
        # LinkedIn login wall.
        people_results: list[dict[str, Any]] = []
        try:
            keyword = " ".join(skills[:6])
            people = await people_search(
                keyword,
                location=parsed.location_constraints,
                limit=settings.people_max_results,
            )
            for p in people:
                people_results.append(
                    {
                        "url": p.get("linkedin_url") or p.get("source_url"),
                        "source": p.get("source", "PEOPLE"),
                        "people_record": p,
                    }
                )
        except Exception as exc:  # pragma: no cover - provider degrades gracefully
            logger.warning("people-provider sourcing failed: %s", exc)

        linkedin_records = self._dedupe_records([*linkedin_xray, *people_results])
        logger.info("discovery: %d LinkedIn candidates (target %d)", len(linkedin_records), settings.linkedin_min_target)

        # --- Phase 2: Fallback only when LinkedIn comes up short ---
        fallback_records: list[dict[str, Any]] = []
        if len(linkedin_records) < settings.linkedin_min_target:
            shortfall = settings.linkedin_min_target - len(linkedin_records)
            logger.info(
                "discovery: LinkedIn under target (%d < %d) — topping up from GitHub + open web",
                len(linkedin_records),
                settings.linkedin_min_target,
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
            )
            fallback_records = self._dedupe_records([*gh_results, *open_web])

        merged = [*linkedin_records, *fallback_records]
        logger.info("discovery: %d unique candidates (linkedin=%d fallback=%d)", len(merged), len(linkedin_records), len(fallback_records))
        return merged

    @staticmethod
    def _dedupe_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen: set[str] = set()
        merged: list[dict[str, Any]] = []
        for item in records:
            url = item.get("url")
            if not url or url in seen:
                continue
            seen.add(url)
            merged.append(item)
        return merged

    async def _profile_candidates(
        self,
        job: JobDescription,
        parsed: jd_parser.ParsedJob,
        records: list[dict[str, Any]],
    ) -> None:
        skills_text = " ".join(s for g in parsed.skills.values() for s in g)
        # JD-side embedding, computed once — lets fit scores blend semantic
        # similarity against the role's skill matrix when real embeddings exist.
        jd_embedding, jd_semantic = await scorer.build_embedding_with_flag(skills_text)
        total = len(records)
        for idx, record in enumerate(records):
            url = record["url"]
            source = record.get("source", "UNKNOWN")
            github_profile = record.get("github_profile")
            people_record = record.get("people_record")

            if people_record:
                # Structured data from a people provider — skip refetch.
                raw_content = people_record.get("raw_bio") or ""
                fetcher_source = people_record.get("source", source)
                github_profile = github_profile or None
            elif url and "linkedin.com/in/" not in url and not github_profile:
                fetched = await route_and_fetch_profile(url)
                raw_content = fetched.get("content", "")
                fetcher_source = fetched.get("source", source)
            elif github_profile:
                enriched_profile = await self._enrich_github_profile(github_profile)
                fetched = {"content": enriched_profile.get("bio") or "", "source": "GITHUB"}
                raw_content = fetched.get("content", "")
                fetcher_source = "GITHUB"
                github_profile = enriched_profile
            else:
                fetched = await route_and_fetch_profile(url)
                raw_content = fetched.get("content", "")
                fetcher_source = fetched.get("source", source)

            candidate_obj = normalizer.normalize_candidate(
                raw_content=raw_content,
                source=fetcher_source,
                url=url,
                github_profile=github_profile,
                people_record=people_record,
            )

            # Hard location filter: a candidate whose location we can determine
            # must be in the required country (Bangalore -> India). Candidates
            # with an unknown location are kept, since dropping them could
            # empty the pool on thin data.
            if not matches_location(candidate_obj.get("location"), parsed.location_constraints):
                logger.info(
                    "skipping %r — location %r does not match constraint %r",
                    candidate_obj.get("full_name"),
                    candidate_obj.get("location"),
                    parsed.location_constraints,
                )
                continue

            # Contact resolution waterfall
            resolved = await self.enricher.execute_waterfall(
                bio_text=candidate_obj["raw_bio"] or "",
                github_username=candidate_obj.get("github_username"),
                full_name=candidate_obj["full_name"],
                company_domain=_company_domain(candidate_obj),
            )

            # Score + summarize + embed
            candidate_embedding, candidate_semantic = await scorer.build_embedding_with_flag(
                f"{candidate_obj['full_name']} {candidate_obj['headline'] or ''} {candidate_obj['raw_bio'] or ''}"
            )
            fit_score = scorer.compute_fit_score_semantic(
                parsed.skills,
                candidate_obj["raw_bio"] or skills_text,
                jd_embedding,
                candidate_embedding,
                semantic=jd_semantic and candidate_semantic,
            )
            summary = await scorer.generate_summary(candidate_obj["raw_bio"], candidate_obj["full_name"])
            embedding = candidate_embedding

            profile = await self._upsert_candidate(candidate_obj)
            profile.fit_score = fit_score
            profile.ai_summary = summary
            profile.embedding = embedding

            # Talent Pool: drop this profile into every matching skill card.
            await talent_pool.classify_profile(self.session, profile)

            if resolved.get("status") == "RESOLVED":
                await self._upsert_contact(profile, resolved)

            await self._link_job(job, profile, source, fit_score)

            progress = 35 + int((idx + 1) / max(total, 1) * 60)
            await self._set_progress(job, min(progress, 99))

    async def _enrich_github_profile(self, search_item: dict[str, Any]) -> dict[str, Any]:
        """Fetch the full GitHub user profile so real name/bio/company load.

        The search API returns only login/html_url — calling ``fetch_user``
        replaces the record with the enriched payload (name, bio, company,
        location, blog) so candidates don't appear as raw usernames.
        """
        username = search_item.get("login")
        if not username:
            return search_item
        full = await github_source.fetch_user(username)
        if full:
            # Prefer search-item fields, but name/bio come from the full profile.
            full.setdefault("html_url", search_item.get("html_url"))
            return full
        return search_item

    async def _upsert_candidate(self, candidate_obj: dict[str, Any]) -> CandidateProfile:
        result = await self.session.execute(
            select(CandidateProfile).where(
                CandidateProfile.linkedin_url == candidate_obj.get("linkedin_url")
            )
            if candidate_obj.get("linkedin_url")
            else select(CandidateProfile).where(
                CandidateProfile.full_name == candidate_obj["full_name"],
                CandidateProfile.github_url == candidate_obj.get("github_url"),
            )
        )
        profile = result.scalars().first()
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
        self.session.add(
            ContactInfo(
                candidate_id=profile.id,
                email=resolved["email"],
                source_method=resolved["source_method"],
                is_verified=resolved["confidence"] >= 0.9,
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
