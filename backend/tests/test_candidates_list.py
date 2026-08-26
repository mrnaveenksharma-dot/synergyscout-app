"""Candidate list filters: the ``has_verified_email`` "Outreach-Ready" filter.

The dashboard's "Outreach-Ready" tile deep-links to the talent pool with
``has_verified_email=true``. That filter must return only candidates who have at
least one ContactInfo row that is both verified and carries an email — and each
matching candidate exactly once, even with several contacts.
"""

import pytest

from app.api.v1.endpoints.candidates import list_candidates
from app.models import CandidateProfile, ContactInfo

pytestmark = pytest.mark.asyncio


async def _candidate(db_session, name: str, *, fit=50.0) -> CandidateProfile:
    profile = CandidateProfile(full_name=name, headline=f"{name} headline", fit_score=fit)
    db_session.add(profile)
    await db_session.flush()
    return profile


async def _contact(db_session, candidate_id, *, email, verified) -> None:
    db_session.add(
        ContactInfo(
            candidate_id=candidate_id,
            email=email,
            source_method="HUNTER_FINDER",
            is_verified=verified,
            confidence_score=0.9,
        )
    )
    await db_session.flush()


async def test_has_verified_email_returns_only_verified_with_email(db_session):
    verified = await _candidate(db_session, "Verified Val", fit=90.0)
    await _contact(db_session, verified.id, email="val@x.com", verified=True)

    unverified = await _candidate(db_session, "Unverified Uma")
    await _contact(db_session, unverified.id, email="uma@x.com", verified=False)

    no_email = await _candidate(db_session, "NoEmail Ned")
    await _contact(db_session, no_email.id, email=None, verified=True)

    no_contact = await _candidate(db_session, "Bare Bea")  # noqa: F841

    out = await list_candidates(min_fit_score=0.0, limit=25, offset=0, has_verified_email=True, db=db_session)

    assert out["total"] == 1
    assert [c.full_name for c in out["items"]] == ["Verified Val"]


async def test_has_verified_email_dedupes_multiple_contacts(db_session):
    profile = await _candidate(db_session, "Multi Mia", fit=80.0)
    await _contact(db_session, profile.id, email="mia1@x.com", verified=True)
    await _contact(db_session, profile.id, email="mia2@x.com", verified=True)

    out = await list_candidates(min_fit_score=0.0, limit=25, offset=0, has_verified_email=True, db=db_session)

    assert out["total"] == 1
    assert len(out["items"]) == 1
    assert out["items"][0].full_name == "Multi Mia"


async def test_no_filter_returns_everyone(db_session):
    await _candidate(db_session, "Alpha")
    await _candidate(db_session, "Beta")

    out = await list_candidates(min_fit_score=0.0, limit=25, offset=0, db=db_session)

    assert out["total"] == 2
