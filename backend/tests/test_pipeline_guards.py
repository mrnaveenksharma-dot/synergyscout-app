"""Tests for the two skip guards in the profiling loop (B3).

The bug these pin down: a failed fetch returned ``{"content": ""}``, which the
pipeline could not tell apart from a successful fetch of a blank page. So it went
on to spend a contact waterfall, an LLM summary and an embedding on an empty
string, and then wrote the result into the pool as a candidate called "Unknown
Candidate" — permanently, and into the vector index the internal-pool search
reads from. Every run added more of them.

Database-backed because the thing being asserted is that no row is written.
"""

import pytest
from sqlalchemy import select

from app.models import CandidateProfile, JobCandidate, JobDescription
from app.services import pipeline as pipeline_module
from app.services.jd_parser import ParsedJob
from app.services.pipeline import Pipeline, _has_identity


@pytest.fixture
def job() -> JobDescription:
    return JobDescription(
        title="Backend Engineer",
        raw_text="We need a backend engineer.",
        status="SOURCING",
    )


@pytest.fixture
def parsed() -> ParsedJob:
    return ParsedJob(title="Backend Engineer", skills={"must_have": ["Python"]})


@pytest.fixture
async def pipeline(db_session, job):
    db_session.add(job)
    await db_session.commit()
    pipe = Pipeline(db_session)

    async def no_contact_lookup(**_kwargs):
        # No network from a test, and it also proves the point: on the skip paths
        # this must never be reached at all.
        return {"status": "UNRESOLVED", "email": None, "confidence": 0.0}

    pipe.enricher.execute_waterfall = no_contact_lookup  # type: ignore[method-assign]
    return pipe


# --------------------------------------------------------------------------
# _has_identity — pure, no database
# --------------------------------------------------------------------------


def test_unknown_candidate_with_no_key_has_no_identity():
    """The normalizer's last-resort name. Honest to display, useless as a row:
    it has no dedupe key, so it cannot match itself on the next run and every
    run would add another one."""
    assert _has_identity({"full_name": "Unknown Candidate"}) is False


def test_unknown_candidate_matching_is_case_insensitive():
    assert _has_identity({"full_name": "unknown candidate"}) is False
    assert _has_identity({"full_name": "  UNKNOWN CANDIDATE  "}) is False


def test_empty_name_with_no_key_has_no_identity():
    assert _has_identity({}) is False
    assert _has_identity({"full_name": "   "}) is False


def test_a_real_name_is_an_identity():
    assert _has_identity({"full_name": "Rahul Sharma"}) is True


def test_a_keyed_profile_with_no_display_name_is_still_a_person():
    """A GitHub account with no display name set is a real, contactable human —
    the username identifies them, so this must not be swept up by the guard."""
    assert (
        _has_identity(
            {"full_name": "Unknown Candidate", "github_url": "https://github.com/rahuls"}
        )
        is True
    )
    assert (
        _has_identity({"full_name": "", "linkedin_url": "https://linkedin.com/in/rahul"})
        is True
    )
    assert _has_identity({"full_name": "", "emails_found": ["rahul@acme.com"]}) is True


# --------------------------------------------------------------------------
# The failed-fetch guard
# --------------------------------------------------------------------------


async def test_failed_fetch_writes_no_candidate(pipeline, db_session, job, parsed, monkeypatch):
    async def failed_fetch(url, record=None, crawler=None):
        return {"source": "EXA", "content": "", "url": url, "ok": False}

    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", failed_fetch)

    await pipeline._profile_candidates(
        job, parsed, [{"url": "https://linkedin.com/in/ghost", "source": "EXA"}]
    )

    assert (await db_session.scalars(select(CandidateProfile))).all() == []
    assert (await db_session.scalars(select(JobCandidate))).all() == []
    assert pipeline._fetch_failures == 1


async def test_failed_fetch_never_spends_a_contact_credit(
    pipeline, db_session, job, parsed, monkeypatch
):
    """The waterfall is the expensive step — it burns paid verifier credits. On a
    fetch that produced nothing there is no bio to mine and no name to guess an
    address from, so reaching it at all is pure waste."""
    calls: list[str] = []

    async def failed_fetch(url, record=None, crawler=None):
        return {"source": "EXA", "content": "", "url": url, "ok": False}

    async def tracking_waterfall(**kwargs):
        calls.append(kwargs.get("full_name") or "")
        return {"status": "UNRESOLVED", "email": None, "confidence": 0.0}

    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", failed_fetch)
    pipeline.enricher.execute_waterfall = tracking_waterfall  # type: ignore[method-assign]

    await pipeline._profile_candidates(
        job, parsed, [{"url": "https://linkedin.com/in/ghost", "source": "EXA"}]
    )
    assert calls == []


async def test_progress_still_advances_across_skipped_candidates(
    pipeline, db_session, job, parsed, monkeypatch
):
    """A run where every fetch fails must still finish the bar rather than
    freezing at 35% and looking hung to the user."""

    async def failed_fetch(url, record=None, crawler=None):
        return {"source": "EXA", "content": "", "url": url, "ok": False}

    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", failed_fetch)

    records = [
        {"url": f"https://linkedin.com/in/ghost-{i}", "source": "EXA"} for i in range(4)
    ]
    await pipeline._profile_candidates(job, parsed, records)

    assert pipeline._fetch_failures == 4
    assert job.progress == 95


async def test_a_good_fetch_beside_failures_still_lands(
    pipeline, db_session, job, parsed, monkeypatch
):
    """The guard has to skip the failures without dropping the real person found
    between them — otherwise it would trade one bug for a worse one."""

    async def selective_fetch(url, record=None, crawler=None):
        if "real" in url:
            return {
                "source": "EXA",
                "content": "Rahul Sharma\nBackend Engineer at Acme\nPython, FastAPI",
                "url": url,
                "ok": True,
            }
        return {"source": "EXA", "content": "", "url": url, "ok": False}

    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", selective_fetch)

    records = [
        {"url": "https://linkedin.com/in/ghost-1", "source": "EXA"},
        {"url": "https://linkedin.com/in/real-person", "source": "EXA"},
        {"url": "https://linkedin.com/in/ghost-2", "source": "EXA"},
    ]
    await pipeline._profile_candidates(job, parsed, records)

    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert len(rows) == 1
    assert rows[0].full_name == "Rahul Sharma"
    assert pipeline._fetch_failures == 2


# --------------------------------------------------------------------------
# The no-identity guard: the fetch worked, but nothing identifying came back
# --------------------------------------------------------------------------


async def test_unnamed_unkeyed_profile_is_not_written(
    pipeline, db_session, job, parsed, monkeypatch
):
    """A page that fetched fine but parsed to nothing — a login wall, a "profile
    unavailable" placeholder. The normalizer names it "Unknown Candidate"; that
    must not become a row."""

    async def blank_page(url, record=None, crawler=None):
        return {
            "source": "CAMOUFOX_STEALTH",
            "content": "Sign in to view this profile",
            "url": url,
            "ok": True,
        }

    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", blank_page)

    await pipeline._profile_candidates(
        job, parsed, [{"url": "https://example.com/wall", "source": "SERPER"}]
    )

    assert (await db_session.scalars(select(CandidateProfile))).all() == []
    assert pipeline._fetch_failures == 1


async def test_a_linkedin_url_carries_its_own_identity(
    pipeline, db_session, job, parsed, monkeypatch
):
    """Content that parses to no name is still a real person when the URL it came
    from is a profile slug — the slug is the identity key, so this is kept."""

    async def blank_page(url, record=None, crawler=None):
        return {
            "source": "EXA",
            "content": "Sign in to view this profile",
            "url": url,
            "ok": True,
        }

    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", blank_page)

    await pipeline._profile_candidates(
        job, parsed, [{"url": "https://linkedin.com/in/rahul-sharma", "source": "EXA"}]
    )

    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert len(rows) == 1
    assert rows[0].dedupe_key == "li:rahul-sharma"
    assert pipeline._fetch_failures == 0


async def test_people_provider_record_with_an_empty_bio_is_not_a_failed_fetch(
    pipeline, db_session, job, parsed
):
    """Structured provider data is not scraped text: it carries a name and a
    headline even when the bio is empty, so an empty bio must not be read as a
    failed fetch and thrown away."""
    records = [
        {
            "url": "https://linkedin.com/in/priya-nair",
            "source": "PEOPLE_PROVIDER",
            "people_record": {
                "full_name": "Priya Nair",
                "headline": "Senior Backend Engineer",
                "raw_bio": "",
                "source": "PEOPLE_PROVIDER",
            },
        }
    ]
    await pipeline._profile_candidates(job, parsed, records)

    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert len(rows) == 1
    assert rows[0].full_name == "Priya Nair"
    assert pipeline._fetch_failures == 0
