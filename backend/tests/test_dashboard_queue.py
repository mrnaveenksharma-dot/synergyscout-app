"""Dashboard "Today" worklist (6.1): the candidate-level action queue.

The queue answers "who needs something right now", in priority order:

* replies to act on (RESPONDED/INTERESTED) come first;
* then follow-ups that need a hand (a PAUSED manual step, or an ACTIVE email
  step already past its send time);
* then freshly sourced candidates (stage SOURCED), newest first.

These drive the endpoint directly against the DB, mirroring test_cadence.
"""

from datetime import timedelta

import pytest

from app.api.v1.endpoints.dashboard import _now, dashboard_queue
from app.models import (
    CandidateProfile,
    JobCandidate,
    JobDescription,
    OutreachEnrollment,
)

pytestmark = pytest.mark.asyncio


async def _job(db_session, title="Backend Engineer") -> JobDescription:
    job = JobDescription(title=title, raw_text="JD", status="COMPLETE")
    db_session.add(job)
    await db_session.flush()
    return job


async def _link(
    db_session,
    job: JobDescription,
    *,
    name: str,
    stage: str = "SOURCED",
    outreach_status: str = "NOT_CONTACTED",
    outreach_channel: str | None = None,
) -> JobCandidate:
    profile = CandidateProfile(full_name=name, headline=f"{name} headline")
    db_session.add(profile)
    await db_session.flush()
    link = JobCandidate(
        job_id=job.id,
        candidate_id=profile.id,
        source_channel="XRAY",
        stage=stage,
        outreach_status=outreach_status,
        outreach_channel=outreach_channel,
    )
    db_session.add(link)
    await db_session.flush()
    return link


async def test_replies_surface_first(db_session):
    job = await _job(db_session)
    await _link(
        db_session, job, name="Interested Ivy", stage="OUTREACH",
        outreach_status="INTERESTED", outreach_channel="EMAIL",
    )
    await _link(
        db_session, job, name="Responded Ravi", stage="OUTREACH",
        outreach_status="RESPONDED", outreach_channel="LINKEDIN",
    )
    # Not a reply — should not appear in the replies section.
    await _link(db_session, job, name="Fresh Fara", stage="SOURCED")

    out = await dashboard_queue(db_session)

    assert out["counts"]["replies"] == 2
    names = {r["candidate_name"] for r in out["replies"]}
    assert names == {"Interested Ivy", "Responded Ravi"}


async def test_new_candidates_only_sourced(db_session):
    job = await _job(db_session)
    await _link(db_session, job, name="Sourced Sam", stage="SOURCED")
    await _link(db_session, job, name="Screening Sara", stage="SCREENING")

    out = await dashboard_queue(db_session)

    assert out["counts"]["new_candidates"] == 1
    assert out["new_candidates"][0]["candidate_name"] == "Sourced Sam"


async def test_paused_and_overdue_followups_but_not_future(db_session):
    job = await _job(db_session)
    now = _now()

    paused_link = await _link(
        db_session, job, name="Paused Pat", stage="OUTREACH",
        outreach_status="CONTACTED", outreach_channel="LINKEDIN",
    )
    overdue_link = await _link(
        db_session, job, name="Overdue Omar", stage="OUTREACH",
        outreach_status="CONTACTED", outreach_channel="EMAIL",
    )
    future_link = await _link(
        db_session, job, name="Future Fin", stage="OUTREACH",
        outreach_status="CONTACTED", outreach_channel="EMAIL",
    )

    db_session.add_all(
        [
            OutreachEnrollment(
                job_candidate_id=paused_link.id, state="PAUSED",
                channel="LINKEDIN", step_index=1, next_send_at=None,
            ),
            OutreachEnrollment(
                job_candidate_id=overdue_link.id, state="ACTIVE",
                channel="EMAIL", step_index=1,
                next_send_at=now - timedelta(hours=1),
            ),
            OutreachEnrollment(
                job_candidate_id=future_link.id, state="ACTIVE",
                channel="EMAIL", step_index=1,
                next_send_at=now + timedelta(hours=48),
            ),
        ]
    )
    await db_session.flush()

    out = await dashboard_queue(db_session)

    assert out["counts"]["followups"] == 2
    names = {f["candidate_name"] for f in out["followups"]}
    assert names == {"Paused Pat", "Overdue Omar"}


async def test_empty_queue(db_session):
    out = await dashboard_queue(db_session)
    assert out["counts"] == {"replies": 0, "followups": 0, "new_candidates": 0}
    assert out["replies"] == []
    assert out["followups"] == []
    assert out["new_candidates"] == []
