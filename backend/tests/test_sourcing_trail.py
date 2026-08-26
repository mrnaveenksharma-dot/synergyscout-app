"""Tests for the per-candidate sourcing trail (#29/#30).

"Against each profile sourced, I want to know very briefly what was involved in
getting the profile." The trail is three plain-language lines — how they were
searched for, how the profile was fetched, how the email was found — built from
facts the pipeline already computed, stored on ``raw_data`` and lifted into a
typed field by the read schema.

These pin the two ends: the builder produces the right sentence for each path
(free vs paid search, free vs paid fetch, verified vs guessed email), and the
schema surfaces it from the JSONB blob so the frontend gets a typed object.
"""

from app.schemas.candidate import CandidateRead, SourcingTrail
from app.services.pipeline import _build_sourcing_trail


def _resolved(status="RESOLVED", *, method="HUNTER_FINDER", verified=True):
    return {"status": status, "source_method": method, "verified": verified}


def test_free_pass_free_fetch_verified_email():
    trail = _build_sourcing_trail(
        {"url": "https://x.com/in/a", "search_paid": False},
        "CRAWL4AI",
        _resolved(method="REGEX", verified=True),
    )
    assert trail["search"] == "found on the free search pass"
    assert trail["fetch"] == "public web page read for free"
    assert trail["contact"] == "email found and confirmed deliverable"
    assert trail["search_paid"] is False
    assert trail["contact_verified"] is True


def test_paid_search_paid_linkedin_fetch():
    trail = _build_sourcing_trail(
        {"url": "https://linkedin.com/in/a", "search_paid": True},
        "EXA",
        _resolved(method="HUNTER_FINDER", verified=False),
    )
    assert trail["search"] == "found by paid search after the free pass came up short"
    assert "Exa (paid)" in trail["fetch"]
    # Unverified Hunter result → honest "guessed but not confirmed".
    assert trail["contact"] == "a likely email was guessed but not confirmed"


def test_people_provider_record_reports_no_separate_fetch():
    trail = _build_sourcing_trail(
        {"url": "https://linkedin.com/in/a", "people_record": {"full_name": "A"}},
        "APOLLO",
        _resolved(),
    )
    assert "people-data provider" in trail["search"]
    assert "no separate fetch" in trail["fetch"]


def test_self_published_email_from_github_commit():
    trail = _build_sourcing_trail(
        {"url": "https://github.com/a", "search_paid": False},
        "GITHUB",
        _resolved(method="GITHUB_COMMIT", verified=False),
    )
    assert trail["fetch"] == "GitHub profile read for free"
    assert trail["contact"] == "email taken from their own public profile"


def test_no_email_found():
    trail = _build_sourcing_trail(
        {"url": "https://x.com/in/a", "search_paid": False},
        "CRAWL4AI",
        {"status": "UNRESOLVED"},
    )
    assert trail["contact"] == "no email found"


def test_schema_lifts_trail_from_raw_data():
    """The read schema surfaces ``raw_data['sourcing_trail']`` as a typed field so
    the frontend never has to reach into the JSONB blob (#30)."""
    trail = {
        "search": "found on the free search pass",
        "fetch": "public web page read for free",
        "contact": "no email found",
        "search_paid": False,
    }
    read = CandidateRead.model_validate(
        {
            "id": "c1",
            "full_name": "Jane Doe",
            "fit_score": 72.0,
            "raw_data": {"sourcing_trail": trail, "other": "kept"},
            "created_at": "2026-08-14T00:00:00",
        }
    )
    assert isinstance(read.sourcing_trail, SourcingTrail)
    assert read.sourcing_trail.search == "found on the free search pass"
    assert read.sourcing_trail.contact == "no email found"


def test_schema_tolerates_missing_or_malformed_trail():
    for raw in (None, {}, {"sourcing_trail": "not a dict"}, {"sourcing_trail": {"bad": 1}}):
        read = CandidateRead.model_validate(
            {
                "id": "c1",
                "full_name": "Jane Doe",
                "fit_score": 0.0,
                "raw_data": raw,
                "created_at": "2026-08-14T00:00:00",
            }
        )
        assert read.sourcing_trail is None
