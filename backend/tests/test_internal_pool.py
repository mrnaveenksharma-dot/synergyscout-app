"""The internal pool is searched before any external discovery (4.1).

Before this, the Talent Lake was write-only: every run rediscovered — and paid
again for — people already stored with a complete profile and embedding. These
tests pin the read-first behaviour:

* Candidates already in the pool that fit the job are attached for free, tagged
  INTERNAL_POOL, with no fetch.
* The external target drops by what the pool supplied, but never below the floor,
  so the pool still grows.
* A pool hit is not then rediscovered and paid for.

Database-backed, because the assertion is which JobCandidate rows exist and how
they were sourced.
"""

import pytest
from sqlalchemy import select

from app.models import CandidateProfile, JobCandidate, JobDescription
from app.services import pipeline as pipeline_module
from app.services.jd_parser import ParsedJob
from app.services.pipeline import Pipeline

pytestmark = pytest.mark.asyncio

_DIM = pipeline_module.settings.embedding_dim
PROFILE_TEXT = "Backend Engineer at Acme. Python, FastAPI, AWS, Docker."


def _vec(seed: float) -> list[float]:
    vec = [0.0] * _DIM
    vec[0] = 1.0
    vec[1] = seed
    return vec


@pytest.fixture
def parsed() -> ParsedJob:
    return ParsedJob(
        title="Backend Engineer",
        skills={"must_have": ["Python", "FastAPI"], "nice": ["AWS", "Docker"]},
        location_constraints="India",
    )


@pytest.fixture
async def job(db_session) -> JobDescription:
    job = JobDescription(
        title="Backend Engineer",
        raw_text="We need a backend engineer.",
        status="SOURCING",
    )
    db_session.add(job)
    await db_session.flush()
    return job


@pytest.fixture
def pipeline(db_session):
    return Pipeline(db_session)


@pytest.fixture
def semantic_jd(monkeypatch):
    """Force a real (semantic) JD embedding so the pool query runs.

    _jd_embedding is patched to return a fixed unit vector tagged semantic, so the
    test controls the query direction without needing an embedding API.
    """

    async def fake_jd_embedding(self, _job, _skills_text):
        return _vec(0.0), True

    monkeypatch.setattr(Pipeline, "_jd_embedding", fake_jd_embedding)


async def test_a_fitting_pooled_candidate_is_attached_for_free(
    pipeline, db_session, job, parsed, semantic_jd
):
    profile = CandidateProfile(
        full_name="Priya Sharma",
        headline="Backend Engineer",
        location="Bengaluru, India",
        raw_bio=PROFILE_TEXT,
        dedupe_key="li:priya-sharma",
        embedding=_vec(0.01),  # very close to the JD vector
        embedding_is_semantic=True,
    )
    db_session.add(profile)
    await db_session.flush()

    keys, count = await pipeline._source_internal_pool(job, parsed)

    assert count == 1
    assert "li:priya-sharma" in keys
    link = (
        await db_session.execute(
            select(JobCandidate).where(JobCandidate.job_id == job.id)
        )
    ).scalars().first()
    assert link is not None
    assert link.source_channel == "INTERNAL_POOL"


async def test_non_semantic_pool_rows_are_ignored(
    pipeline, db_session, job, parsed, semantic_jd
):
    db_session.add(
        CandidateProfile(
            full_name="Hash Only",
            location="India",
            raw_bio=PROFILE_TEXT,
            dedupe_key="li:hash-only",
            embedding=_vec(0.0),
            embedding_is_semantic=False,  # fallback vector — not trustworthy
        )
    )
    await db_session.flush()

    keys, count = await pipeline._source_internal_pool(job, parsed)

    assert count == 0
    assert not keys


async def test_a_low_fit_pooled_candidate_is_not_attached(
    pipeline, db_session, job, parsed, semantic_jd, monkeypatch
):
    # A stored candidate whose profile has none of the JD's skills should fall
    # below the fit floor even if its embedding happens to sit near the query.
    monkeypatch.setattr(pipeline_module.settings, "internal_pool_min_fit", 55.0)
    db_session.add(
        CandidateProfile(
            full_name="Off Topic",
            location="India",
            raw_bio="Graphic designer. Photoshop, Illustrator, branding.",
            dedupe_key="li:off-topic",
            embedding=_vec(0.01),
            embedding_is_semantic=True,
        )
    )
    await db_session.flush()

    _keys, count = await pipeline._source_internal_pool(job, parsed)

    assert count == 0


async def test_pool_disabled_is_a_noop(
    pipeline, db_session, job, parsed, semantic_jd, monkeypatch
):
    monkeypatch.setattr(pipeline_module.settings, "internal_pool_enabled", False)
    db_session.add(
        CandidateProfile(
            full_name="Priya",
            location="India",
            raw_bio=PROFILE_TEXT,
            dedupe_key="li:priya",
            embedding=_vec(0.01),
            embedding_is_semantic=True,
        )
    )
    await db_session.flush()

    keys, count = await pipeline._source_internal_pool(job, parsed)

    assert (keys, count) == (set(), 0)


async def test_external_target_drops_by_pool_yield_but_keeps_a_floor(
    pipeline, monkeypatch
):
    monkeypatch.setattr(pipeline_module.settings, "linkedin_min_target", 20)
    monkeypatch.setattr(pipeline_module.settings, "internal_pool_external_floor", 0.5)

    # 8 from the pool -> ask externally for 12.
    assert pipeline._external_target(8) == 12
    # A huge internal yield can't drive external discovery below the floor (10).
    assert pipeline._external_target(100) == 10
    # Nothing from the pool -> full target.
    assert pipeline._external_target(0) == 20


async def test_profiling_skips_candidates_already_attached_from_the_pool(
    pipeline, db_session, job, parsed, monkeypatch
):
    """A person found for free must not then be rediscovered and paid for."""
    calls: list[str] = []

    async def counting_fetch(url, record=None, crawler=None):
        calls.append(url)
        return {"source": "EXA", "content": PROFILE_TEXT, "url": url, "ok": True}

    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", counting_fetch)

    async def no_contact(**_kwargs):
        return {"status": "UNRESOLVED", "email": None, "confidence": 0.0}

    pipeline.enricher.execute_waterfall = no_contact  # type: ignore[method-assign]

    record = {"url": "https://linkedin.com/in/priya-sharma", "source": "LINKEDIN"}
    await pipeline._profile_candidates(
        job, parsed, [record], exclude_keys={"li:priya-sharma"}
    )

    assert calls == []  # never fetched
    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert rows == []
