"""Dashboard overview (command center): trend deltas and the honest run feed.

The overview endpoint now carries three things the command-center dashboard
leans on beyond the funnel counts:

* ``totals.sourced_today`` / ``totals.verified_today`` — trend deltas measured
  from midnight (UTC) today, so the metric tiles can show "↑ N today";
* ``runs`` — a real ``SourcingRun`` feed (no fabricated per-tool traces),
  RUNNING first, then most-recent finished, capped at 8.

These run directly against the DB, mirroring test_dashboard_queue.
"""

from datetime import timedelta

import pytest

from app.api.v1.endpoints.dashboard import _now, _today_start, dashboard_overview
from app.models import (
    CandidateProfile,
    ContactInfo,
    JobCandidate,
    JobDescription,
    SourcingRun,
)

pytestmark = pytest.mark.asyncio


async def _job(db_session, title="Backend Engineer", status="COMPLETE") -> JobDescription:
    job = JobDescription(title=title, raw_text="JD", status=status)
    db_session.add(job)
    await db_session.flush()
    return job


async def _link(
    db_session,
    job: JobDescription,
    *,
    name: str,
    stage: str = "SOURCED",
    created_at=None,
) -> JobCandidate:
    profile = CandidateProfile(full_name=name, headline=f"{name} headline")
    db_session.add(profile)
    await db_session.flush()
    link = JobCandidate(
        job_id=job.id,
        candidate_id=profile.id,
        source_channel="XRAY",
        stage=stage,
    )
    db_session.add(link)
    await db_session.flush()
    if created_at is not None:
        link.created_at = created_at
        await db_session.flush()
    return link


async def _contact(
    db_session,
    candidate_id: str,
    *,
    email="a@b.com",
    verified=True,
    created_at=None,
) -> ContactInfo:
    contact = ContactInfo(
        candidate_id=candidate_id,
        email=email,
        source_method="HUNTER_FINDER",
        is_verified=verified,
        confidence_score=0.9,
    )
    db_session.add(contact)
    await db_session.flush()
    if created_at is not None:
        contact.created_at = created_at
        await db_session.flush()
    return contact


async def test_sourced_today_counts_only_since_midnight(db_session):
    job = await _job(db_session)
    yesterday = _today_start() - timedelta(hours=2)
    await _link(db_session, job, name="Old Otto", created_at=yesterday)
    await _link(db_session, job, name="Fresh Fara")  # created_at defaults to now

    out = await dashboard_overview(db_session)

    assert out["totals"]["sourced_today"] == 1
    # Both candidates still count toward the running funnel total.
    assert out["totals"]["candidates"] == 2


async def test_verified_today_counts_only_verified_email_since_midnight(db_session):
    job = await _job(db_session)
    link_old = await _link(db_session, job, name="Old Val")
    link_new = await _link(db_session, job, name="New Val")
    link_unverified = await _link(db_session, job, name="Unverified Uma")

    yesterday = _today_start() - timedelta(hours=2)
    await _contact(db_session, link_old.candidate_id, email="old@x.com", created_at=yesterday)
    await _contact(db_session, link_new.candidate_id, email="new@x.com")
    await _contact(
        db_session, link_unverified.candidate_id, email="u@x.com", verified=False
    )

    out = await dashboard_overview(db_session)

    # Two verified contacts overall; only one of them was created today.
    assert out["totals"]["verified_contacts"] == 2
    assert out["totals"]["verified_today"] == 1


async def test_run_feed_puts_running_first_then_newest(db_session):
    job = await _job(db_session)
    now = _now()

    db_session.add_all(
        [
            SourcingRun(
                job_id=job.id, status="COMPLETE", trigger="MANUAL",
                started_at=now - timedelta(hours=5),
                finished_at=now - timedelta(hours=4),
                queries_issued=6, urls_seen=40, new_candidates=3,
                internal_pool_hits=1, api_cost_estimate=1.2,
            ),
            SourcingRun(
                job_id=job.id, status="RUNNING", trigger="SCHEDULED",
                started_at=now - timedelta(hours=1),
                queries_issued=2, urls_seen=10, new_candidates=0,
                internal_pool_hits=0, api_cost_estimate=0.4,
            ),
        ]
    )
    await db_session.flush()

    out = await dashboard_overview(db_session)

    assert len(out["runs"]) == 2
    assert out["runs"][0]["status"] == "RUNNING"
    assert out["runs"][0]["job_title"] == job.title
    assert out["runs"][0]["finished_at"] is None
    assert out["runs"][1]["status"] == "COMPLETE"
    assert out["runs"][1]["queries_issued"] == 6


async def test_run_feed_capped_at_eight(db_session):
    job = await _job(db_session)
    now = _now()
    for i in range(10):
        db_session.add(
            SourcingRun(
                job_id=job.id, status="COMPLETE", trigger="MANUAL",
                started_at=now - timedelta(hours=i + 1),
                finished_at=now - timedelta(hours=i),
            )
        )
    await db_session.flush()

    out = await dashboard_overview(db_session)

    assert len(out["runs"]) == 8


async def test_overview_empty_has_zero_deltas_and_no_runs(db_session):
    out = await dashboard_overview(db_session)

    assert out["totals"]["sourced_today"] == 0
    assert out["totals"]["verified_today"] == 0
    assert out["runs"] == []
