"""The per-run budget, and the order it spends in (A1 + B1 + B2 + B4).

`tests/test_prescreen.py` proves the ranking is right. This file proves the
pipeline actually obeys it, which is a separate question and the one that costs
money: `prescreen.shortlist` returning a good order is worth nothing if
`_profile_candidates` walks past the ceiling anyway.

Three things are pinned here:

* The candidate ceiling stops the loop. Before B4 nothing did — whatever
  discovery returned got a paid fetch, a contact waterfall, an LLM summary and an
  embedding, each. With `xray_max_results` raised from 10 to 100 (A1) that is the
  difference between a cheap run and a ten-times-more-expensive one.
* The paid-fetch allowance is separate, and running out of it does not end the
  run. A people-provider record is already-structured data and a GitHub hit is
  one cheap REST call; neither should be locked out because the browser budget
  is gone.
* The best candidate is profiled first, so that when the ceiling does bite, what
  it cuts off is the bottom of the list rather than an arbitrary slice of it.

Database-backed, because the assertion is about which rows exist afterwards.
"""

import logging

import pytest
from sqlalchemy import select

from app.models import CandidateProfile, JobDescription
from app.services import pipeline as pipeline_module
from app.services.jd_parser import ParsedJob
from app.services.pipeline import Pipeline

PROFILE_TEXT = "Backend Engineer at Acme. Python, FastAPI, AWS, Docker."


@pytest.fixture
def job() -> JobDescription:
    return JobDescription(
        title="Backend Engineer",
        raw_text="We need a backend engineer.",
        status="SOURCING",
    )


@pytest.fixture
def parsed() -> ParsedJob:
    return ParsedJob(
        title="Backend Engineer",
        skills={"must_have": ["Python", "FastAPI"], "nice": ["AWS", "Docker"]},
    )


@pytest.fixture
async def pipeline(db_session, job):
    db_session.add(job)
    await db_session.commit()
    pipe = Pipeline(db_session)

    async def no_contact_lookup(**_kwargs):
        return {"status": "UNRESOLVED", "email": None, "confidence": 0.0}

    pipe.enricher.execute_waterfall = no_contact_lookup  # type: ignore[method-assign]
    return pipe


@pytest.fixture
def fetch_log(monkeypatch) -> list[str]:
    """Record every paid fetch and return a usable profile for each."""
    calls: list[str] = []

    async def counting_fetch(url, record=None, crawler=None):
        calls.append(url)
        slug = url.rstrip("/").rsplit("/", 1)[-1].replace("-", " ").title()
        return {
            "source": "EXA",
            "content": f"{slug}\n{PROFILE_TEXT}",
            "url": url,
            "ok": True,
        }

    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", counting_fetch)
    return calls


def serp(slug: str, snippet: str = PROFILE_TEXT) -> dict:
    return {
        "url": f"https://linkedin.com/in/{slug}",
        "source": "LINKEDIN",
        "title": f"{slug.replace('-', ' ').title()} - Backend Engineer",
        "snippet": snippet,
    }


def person(slug: str, name: str, location: str = "Bengaluru, India") -> dict:
    """A people-provider record: structured, and free to profile."""
    return {
        "url": f"https://linkedin.com/in/{slug}",
        "source": "PEOPLE_PROVIDER",
        "people_record": {
            "full_name": name,
            "headline": "Senior Backend Engineer",
            "location": location,
            "raw_bio": PROFILE_TEXT,
            "source": "PEOPLE_PROVIDER",
        },
    }


# --------------------------------------------------------------------------
# The candidate ceiling
# --------------------------------------------------------------------------


async def test_the_candidate_ceiling_stops_the_run(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 3)

    await pipeline._profile_candidates(job, parsed, [serp(f"p{i}") for i in range(10)])

    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert len(rows) == 3
    assert len(fetch_log) == 3


async def test_a_run_under_the_ceiling_is_untouched_by_it(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    """The cap is a ceiling, not a target — it must not change a small run."""
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 50)

    await pipeline._profile_candidates(job, parsed, [serp(f"p{i}") for i in range(4)])

    assert len((await db_session.scalars(select(CandidateProfile))).all()) == 4


async def test_a_ceiling_of_zero_still_profiles_one_candidate(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    """A misconfigured 0 must not silently turn every run into a no-op that looks
    identical to "found nobody"."""
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 0)

    await pipeline._profile_candidates(job, parsed, [serp(f"p{i}") for i in range(5)])

    assert len((await db_session.scalars(select(CandidateProfile))).all()) == 1


async def test_skipped_candidates_do_not_count_as_fetch_failures(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    """Stopping on budget is a decision; a failed fetch is a fault. Conflating
    them would make the run's failure count meaningless and could trip the
    downstream failure reporting on a perfectly healthy run."""
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 2)

    await pipeline._profile_candidates(job, parsed, [serp(f"p{i}") for i in range(8)])

    assert pipeline._fetch_failures == 0


async def test_the_progress_bar_still_finishes_when_the_budget_bites(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    """A run that stopped early on purpose must not leave the bar frozen at 35%,
    which is indistinguishable from a hung run to the person watching it."""
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 3)

    await pipeline._profile_candidates(job, parsed, [serp(f"p{i}") for i in range(12)])

    assert job.progress == 95


async def test_the_budget_stop_is_logged(
    pipeline, job, parsed, fetch_log, monkeypatch, caplog
):
    """Otherwise a run that stopped on budget and a run that found nothing look
    the same from the outside."""
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 2)

    with caplog.at_level(logging.INFO, logger=pipeline_module.__name__):
        await pipeline._profile_candidates(job, parsed, [serp(f"p{i}") for i in range(6)])

    assert "run budget reached" in caplog.text


async def test_the_prescreen_summary_is_logged(
    pipeline, job, parsed, fetch_log, caplog
):
    with caplog.at_level(logging.INFO, logger=pipeline_module.__name__):
        await pipeline._profile_candidates(job, parsed, [serp("p1"), serp("p2")])

    assert "prescreen:" in caplog.text


# --------------------------------------------------------------------------
# The paid-fetch allowance, which is a different budget
# --------------------------------------------------------------------------


async def test_the_paid_fetch_allowance_caps_fetches(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 50)
    monkeypatch.setattr(pipeline_module.settings, "max_paid_fetches_per_run", 2)

    await pipeline._profile_candidates(job, parsed, [serp(f"p{i}") for i in range(8)])

    assert len(fetch_log) == 2


async def test_a_free_record_still_lands_after_the_fetch_budget_is_gone(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    """The whole reason the loop continues instead of breaking. A people-provider
    record behind six exhausted URLs costs nothing, and dropping it would throw
    away the cheapest candidates in the run."""
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 50)
    monkeypatch.setattr(pipeline_module.settings, "max_paid_fetches_per_run", 1)
    monkeypatch.setattr(pipeline_module.settings, "prescreen_location_filter", False)

    records = [serp(f"p{i}") for i in range(6)]
    records.append(person("priya-nair", "Priya Nair"))

    await pipeline._profile_candidates(job, parsed, records)

    names = {r.full_name for r in (await db_session.scalars(select(CandidateProfile))).all()}
    assert "Priya Nair" in names
    assert len(fetch_log) == 1


async def test_a_structured_record_never_spends_the_fetch_allowance(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    monkeypatch.setattr(pipeline_module.settings, "max_paid_fetches_per_run", 1)

    records = [person(f"p{i}", f"Person {i}") for i in range(4)]
    await pipeline._profile_candidates(job, parsed, records)

    assert fetch_log == []
    assert len((await db_session.scalars(select(CandidateProfile))).all()) == 4


# --------------------------------------------------------------------------
# Spend order: the ceiling has to cut the bottom of the list, not a random slice
# --------------------------------------------------------------------------


async def test_the_budget_is_spent_on_the_best_snippets_first(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    """B1's whole point. With room for two, the two profiled must be the two
    whose free SERP snippet showed the stack — not whichever two Google happened
    to list first."""
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 2)

    records = [
        serp("noise-one", snippet="Engineer. 500+ connections. View profile."),
        serp("noise-two", snippet="See who you know. Join to connect."),
        serp("real-one", snippet="Python FastAPI AWS Docker backend engineer"),
        serp("real-two", snippet="FastAPI and Python developer, AWS"),
    ]
    await pipeline._profile_candidates(job, parsed, records)

    assert sorted(u.rsplit("/", 1)[-1] for u in fetch_log) == ["real-one", "real-two"]


async def test_a_snippet_pointing_at_another_country_is_profiled_last(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    """B2: the location check used to run *after* the fetch, the waterfall, the
    summary and the embedding were all paid for."""
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 1)
    parsed.location_constraints = "Bangalore"

    records = [
        serp("abroad", snippet="Seattle, Washington. Python FastAPI AWS Docker"),
        serp("local", snippet="Bengaluru, India. Python FastAPI"),
    ]
    await pipeline._profile_candidates(job, parsed, records)

    assert [u.rsplit("/", 1)[-1] for u in fetch_log] == ["local"]


async def test_nothing_is_excluded_when_the_budget_is_not_binding(
    pipeline, db_session, job, parsed, fetch_log, monkeypatch
):
    """The pre-screen orders; it does not decide. A weak snippet with budget to
    spare is still profiled, because a truncated snippet is a fact about the
    snippet and not about the person."""
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 50)

    records = [
        serp("weak", snippet="Engineer. 500+ connections."),
        serp("strong", snippet="Python FastAPI AWS Docker"),
    ]
    await pipeline._profile_candidates(job, parsed, records)

    assert len(fetch_log) == 2
