"""Follow-up cadence (3.4): the state machine that decides who is due next.

These exercise the cadence service directly against the DB with Resend mocked
where a send happens:

* the opener enrolls a candidate and schedules the first follow-up;
* each real send bumps the step and reschedules from the *send* time;
* the sequence completes after the configured number of follow-ups;
* a reply stops it; a "no" stops it permanently and a late send can't revive it;
* a new opener for the same person supersedes their other live cadence;
* ``claim_due`` only returns rows whose next_send_at has passed;
* a due LinkedIn step past the switch threshold moves to a verified email.
"""

import pytest
import respx
from httpx import Response
from sqlalchemy import select

from app.models import (
    CandidateProfile,
    ContactInfo,
    JobCandidate,
    JobDescription,
    OutreachEnrollment,
)
from app.services import cadence, email_sender

pytestmark = pytest.mark.asyncio

SEND_URL = email_sender.SEND_URL


@pytest.fixture(autouse=True)
def resend_configured(monkeypatch):
    monkeypatch.setattr(email_sender.settings, "resend_api_key", "re_test_key")
    monkeypatch.setattr(email_sender.settings, "resend_from_email", "careers@acme.test")
    monkeypatch.setattr(email_sender.settings, "resend_reply_to", None)


@pytest.fixture(autouse=True)
def cadence_config(monkeypatch):
    """Deterministic, short cadence: three follow-ups, switch after two."""
    s = cadence.get_settings()
    monkeypatch.setattr(s, "followup_delays_hours", "72,168,336", raising=False)
    monkeypatch.setattr(s, "followup_max_steps", 3, raising=False)
    monkeypatch.setattr(s, "followup_switch_to_email_after", 2, raising=False)


async def _make_link(
    db_session, *, key: str, email: str | None = None, verified: bool = True
) -> tuple[JobDescription, CandidateProfile, JobCandidate]:
    job = JobDescription(title="Backend Engineer", raw_text="JD", status="SOURCING")
    profile = CandidateProfile(full_name="Asha Rao", dedupe_key=key)
    db_session.add_all([job, profile])
    await db_session.flush()
    if email:
        db_session.add(
            ContactInfo(
                candidate_id=profile.id,
                email=email,
                source_method="HUNTER_FINDER",
                is_verified=verified,
                confidence_score=0.9,
            )
        )
    link = JobCandidate(
        job_id=job.id, candidate_id=profile.id, source_channel="XRAY"
    )
    db_session.add(link)
    await db_session.flush()
    return job, profile, link


async def _enrollment(db_session, link_id: str) -> OutreachEnrollment:
    enr = (
        await db_session.execute(
            select(OutreachEnrollment).where(
                OutreachEnrollment.job_candidate_id == link_id
            )
        )
    ).scalars().first()
    assert enr is not None, "expected an enrollment row"
    return enr


async def test_opener_enrolls_and_schedules_first_followup(db_session):
    _job, _profile, link = await _make_link(db_session, key="c1")
    now = cadence._now()

    enr = await cadence.record_send(db_session, link, channel="LINKEDIN", sent_at=now)

    assert enr.state == "ACTIVE"
    assert enr.step_index == 0
    assert enr.channel == "LINKEDIN"
    # First follow-up is 72h after the opener's send time.
    assert enr.next_send_at is not None
    delta = enr.next_send_at - now
    assert abs(delta.total_seconds() - 72 * 3600) < 5


async def test_each_send_reschedules_from_send_time(db_session):
    _job, _profile, link = await _make_link(db_session, key="c2")
    t0 = cadence._now()
    await cadence.record_send(db_session, link, channel="LINKEDIN", sent_at=t0)

    t1 = t0.replace(microsecond=0)
    enr = await cadence.record_send(db_session, link, channel="LINKEDIN", sent_at=t1)
    assert enr.step_index == 1
    # Second follow-up is 168h after the *second* send, not the opener.
    assert enr.next_send_at is not None
    delta = enr.next_send_at - t1
    assert abs(delta.total_seconds() - 168 * 3600) < 5


async def test_sequence_completes_after_max_followups(db_session):
    _job, _profile, link = await _make_link(db_session, key="c3")
    now = cadence._now()
    # Opener + three follow-ups = four sends; the fourth completes it.
    for _ in range(4):
        enr = await cadence.record_send(
            db_session, link, channel="LINKEDIN", sent_at=now
        )
    assert enr.state == "COMPLETED"
    assert enr.stop_reason == "MAX_STEPS"
    assert enr.next_send_at is None


async def test_reply_stops_the_cadence(db_session):
    _job, _profile, link = await _make_link(db_session, key="c4")
    await cadence.record_send(db_session, link, channel="LINKEDIN", sent_at=cadence._now())

    await cadence.record_reply(db_session, link, declined=False)

    enr = await _enrollment(db_session, link.id)
    assert enr.state == "STOPPED"
    assert enr.stop_reason == "REPLIED"
    assert enr.next_send_at is None


async def test_decline_is_permanent_and_a_later_send_cannot_revive_it(db_session):
    _job, _profile, link = await _make_link(db_session, key="c5")
    await cadence.record_send(db_session, link, channel="LINKEDIN", sent_at=cadence._now())
    await cadence.record_reply(db_session, link, declined=True)

    enr = await cadence.record_send(
        db_session, link, channel="LINKEDIN", sent_at=cadence._now()
    )
    assert enr.state == "STOPPED"
    assert enr.stop_reason == "DECLINED"
    assert enr.next_send_at is None


async def test_new_opener_supersedes_other_live_cadence_for_same_person(db_session):
    # One candidate, two jobs. The first job enrolls them; the second job's
    # opener must supersede the first so two jobs don't chase the same person.
    job_a = JobDescription(title="Job A", raw_text="JD", status="SOURCING")
    job_b = JobDescription(title="Job B", raw_text="JD", status="SOURCING")
    profile = CandidateProfile(full_name="Asha Rao", dedupe_key="c6")
    db_session.add_all([job_a, job_b, profile])
    await db_session.flush()
    link_a = JobCandidate(job_id=job_a.id, candidate_id=profile.id, source_channel="XRAY")
    link_b = JobCandidate(job_id=job_b.id, candidate_id=profile.id, source_channel="XRAY")
    db_session.add_all([link_a, link_b])
    await db_session.flush()

    await cadence.record_send(db_session, link_a, channel="LINKEDIN", sent_at=cadence._now())
    await cadence.record_send(db_session, link_b, channel="LINKEDIN", sent_at=cadence._now())

    enr_a = await _enrollment(db_session, link_a.id)
    enr_b = await _enrollment(db_session, link_b.id)
    assert enr_a.state == "STOPPED"
    assert enr_a.stop_reason == "SUPERSEDED"
    assert enr_b.state == "ACTIVE"


async def test_claim_due_returns_only_past_due_rows(db_session):
    from datetime import timedelta

    _job, _profile, link = await _make_link(db_session, key="c7")
    enr = await cadence.record_send(
        db_session, link, channel="LINKEDIN", sent_at=cadence._now()
    )
    # Not due yet (72h out).
    assert await cadence.claim_due(db_session) == []
    # Pretend enough time passed.
    assert enr.next_send_at is not None
    future = enr.next_send_at + timedelta(hours=1)
    due = await cadence.claim_due(db_session, now=future)
    assert [e.id for e in due] == [enr.id]


async def test_due_linkedin_step_switches_to_verified_email(db_session, respx_mock):
    _job, _profile, link = await _make_link(
        db_session, key="c8", email="asha@x.test", verified=True
    )
    now = cadence._now()
    # Opener (step 0) then one LinkedIn follow-up (step 1) — that's two attempts,
    # so the next due step should switch to email.
    await cadence.record_send(db_session, link, channel="LINKEDIN", sent_at=now)
    enr = await cadence.record_send(db_session, link, channel="LINKEDIN", sent_at=now)
    assert enr.step_index == 1

    respx.post(SEND_URL).mock(return_value=Response(200, json={"id": "msg_x"}))
    event = await cadence.process_due(db_session, enr)

    assert event is not None
    assert event.channel == "EMAIL"
    assert event.to_address == "asha@x.test"
    # The send re-entered record_send, bumping the step and rescheduling.
    refreshed = await _enrollment(db_session, link.id)
    assert refreshed.channel == "EMAIL"


async def test_due_linkedin_step_pauses_when_no_email(db_session):
    _job, _profile, link = await _make_link(db_session, key="c9", email=None)
    now = cadence._now()
    await cadence.record_send(db_session, link, channel="LINKEDIN", sent_at=now)
    enr = await cadence.record_send(db_session, link, channel="LINKEDIN", sent_at=now)

    result = await cadence.process_due(db_session, enr)
    assert result is None
    refreshed = await _enrollment(db_session, link.id)
    assert refreshed.state == "PAUSED"
