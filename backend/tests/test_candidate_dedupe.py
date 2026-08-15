"""Database-backed tests for the candidate upsert (0.4).

These need a real PostgreSQL because the fix is partly a unique constraint, and
the bug being fixed corrupted rows rather than merely wasting money: two
different people who shared a name were merged into one record, each overwriting
the other's bio.
"""

import pytest
from sqlalchemy import select

from app.models import CandidateProfile
from app.services.pipeline import Pipeline


def _candidate(**kw) -> dict:
    base = {
        "full_name": "Rahul Sharma",
        "headline": None,
        "current_company": None,
        "location": None,
        "linkedin_url": None,
        "github_url": None,
        "portfolio_url": None,
        "raw_bio": "",
        "emails_found": [],
        "source": "TEST",
        "source_url": None,
        "github_username": None,
    }
    base.update(kw)
    return base


@pytest.fixture
def pipeline(db_session):
    return Pipeline(db_session)


async def test_same_name_no_identity_stays_two_people(pipeline, db_session):
    """The 0.4 bug. Two Rahul Sharmas, neither with a profile URL, used to match
    on `full_name == X AND github_url IS NULL` and collapse into one row."""
    first = await pipeline._upsert_candidate(_candidate(raw_bio="Backend engineer in Pune"))
    second = await pipeline._upsert_candidate(_candidate(raw_bio="UX designer in Delhi"))
    await db_session.flush()

    assert first.id != second.id
    assert first.raw_bio == "Backend engineer in Pune"
    assert second.raw_bio == "UX designer in Delhi"
    rows = (
        await db_session.scalars(
            select(CandidateProfile).where(CandidateProfile.full_name == "Rahul Sharma")
        )
    ).all()
    assert len(rows) == 2


async def test_same_linkedin_url_is_one_person(pipeline, db_session):
    first = await pipeline._upsert_candidate(
        _candidate(linkedin_url="https://linkedin.com/in/rahul-sharma", raw_bio="First pass")
    )
    second = await pipeline._upsert_candidate(
        _candidate(linkedin_url="https://linkedin.com/in/rahul-sharma", raw_bio="Second pass")
    )
    await db_session.flush()
    assert first.id == second.id


async def test_every_url_shape_hits_the_same_row(pipeline, db_session):
    """The B5 bug end to end: four strings for one profile, one row.

    Without canonicalisation each shape is a different `dedupe_key`, so the same
    person is inserted four times — and each insert costs a fetch, an enrichment
    waterfall and a verifier credit upstream of here.
    """
    shapes = (
        "https://linkedin.com/in/rahul-sharma",
        "https://www.linkedin.com/in/rahul-sharma/",
        "https://www.linkedin.com/in/rahul-sharma/?originalSubdomain=in",
        "http://LinkedIn.com/in/Rahul-Sharma",
    )
    ids = set()
    for shape in shapes:
        profile = await pipeline._upsert_candidate(_candidate(linkedin_url=shape))
        await db_session.flush()
        ids.add(profile.id)
    assert len(ids) == 1

    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert len(rows) == 1
    assert rows[0].linkedin_url == "https://linkedin.com/in/rahul-sharma"
    assert rows[0].dedupe_key == "li:rahul-sharma"


async def test_github_identity_matches_across_url_shapes(pipeline, db_session):
    first = await pipeline._upsert_candidate(_candidate(github_url="https://github.com/RahulS"))
    await db_session.flush()
    second = await pipeline._upsert_candidate(_candidate(github_url="https://www.github.com/rahuls/"))
    await db_session.flush()
    assert first.id == second.id
    assert first.dedupe_key == "gh:rahuls"


async def test_email_identity_matches(pipeline, db_session):
    first = await pipeline._upsert_candidate(
        _candidate(emails_found=["rahul@acme.com"], raw_bio="one")
    )
    await db_session.flush()
    second = await pipeline._upsert_candidate(
        _candidate(emails_found=["Rahul@Acme.com"], raw_bio="two")
    )
    await db_session.flush()
    assert first.id == second.id


async def test_second_sighting_fills_in_the_missing_url(pipeline, db_session):
    """Found on GitHub first, then on LinkedIn — one person, both URLs.

    The GitHub username is the key both times, so the LinkedIn URL discovered on
    the second pass has to be written onto the existing row or half the identity
    is lost.
    """
    first = await pipeline._upsert_candidate(_candidate(github_url="https://github.com/rahuls"))
    await db_session.flush()
    assert first.linkedin_url is None

    second = await pipeline._upsert_candidate(
        _candidate(
            github_url="https://github.com/rahuls",
            linkedin_url="https://linkedin.com/in/rahul-sharma",
        )
    )
    await db_session.flush()
    assert second.id == first.id
    assert second.linkedin_url == "https://linkedin.com/in/rahul-sharma"


async def test_existing_bio_is_not_wiped_by_an_empty_refetch(pipeline, db_session):
    """A failed fetch returns empty content; it must not erase what we had."""
    first = await pipeline._upsert_candidate(
        _candidate(linkedin_url="https://linkedin.com/in/rahul-sharma", raw_bio="Real bio")
    )
    await db_session.flush()
    second = await pipeline._upsert_candidate(
        _candidate(linkedin_url="https://linkedin.com/in/rahul-sharma", raw_bio="")
    )
    await db_session.flush()
    assert second.id == first.id
    assert second.raw_bio == "Real bio"


async def test_dedupe_key_is_unique_at_the_database_level(db_session):
    """Belt and braces: even if application code slips, the constraint holds."""
    from sqlalchemy.exc import IntegrityError

    db_session.add(CandidateProfile(full_name="A", dedupe_key="li:same-slug"))
    db_session.add(CandidateProfile(full_name="B", dedupe_key="li:same-slug"))
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_null_dedupe_keys_do_not_collide(db_session):
    """PostgreSQL treats NULLs as distinct in a unique index, which is exactly
    what keyless candidates need — otherwise only one could ever exist."""
    db_session.add(CandidateProfile(full_name="A", dedupe_key=None))
    db_session.add(CandidateProfile(full_name="B", dedupe_key=None))
    await db_session.flush()
    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert len(rows) == 2


# --------------------------------------------------------------------------
# The discovery-side dedupe (B5) — no database needed
# --------------------------------------------------------------------------


def test_discovery_dedupe_collapses_url_shapes():
    """Every duplicate surviving this costs a fetch, an enrichment waterfall and
    a verifier credit, so it is the cheapest place to catch them."""
    records = [
        {"url": "https://www.linkedin.com/in/jane-doe/", "source": "LINKEDIN"},
        {"url": "https://linkedin.com/in/jane-doe", "source": "LINKEDIN"},
        {"url": "https://linkedin.com/in/jane-doe?originalSubdomain=in", "source": "EXA"},
        {"url": "http://LinkedIn.com/in/Jane-Doe", "source": "LINKEDIN"},
    ]
    merged = Pipeline._dedupe_records(records)
    assert len(merged) == 1
    assert merged[0]["url"] == "https://linkedin.com/in/jane-doe"


def test_discovery_dedupe_keeps_different_people():
    records = [
        {"url": "https://linkedin.com/in/jane-doe"},
        {"url": "https://linkedin.com/in/jane-doe-2"},
        {"url": "https://github.com/janedoe"},
    ]
    assert len(Pipeline._dedupe_records(records)) == 3


def test_discovery_dedupe_matches_linkedin_against_github_separately():
    """A GitHub URL and a LinkedIn URL are two records at this stage — we have no
    way of knowing they are one person until the profile is fetched."""
    records = [
        {"url": "https://github.com/janedoe"},
        {"url": "https://www.github.com/JaneDoe/"},
    ]
    merged = Pipeline._dedupe_records(records)
    assert len(merged) == 1


def test_discovery_dedupe_drops_records_without_a_url():
    records = [{"url": None, "source": "X"}, {"source": "Y"}, {"url": "  "}]
    assert Pipeline._dedupe_records(records) == []


def test_discovery_dedupe_keeps_non_profile_urls_distinct_by_path():
    """Personal sites have no slug to key on, so the canonical URL is the key."""
    records = [
        {"url": "https://janedoe.dev/about"},
        {"url": "https://janedoe.dev/about/"},
        {"url": "https://janedoe.dev/contact"},
    ]
    assert len(Pipeline._dedupe_records(records)) == 2

