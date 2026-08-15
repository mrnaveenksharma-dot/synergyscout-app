"""Outreach send flow (3.2): the rules that turn a draft into a tracked event.

These exercise ``send_outreach`` end to end against the DB, with Resend mocked:

* email sends → a SENT event + the funnel advances to CONTACTED;
* no address on file → a clean 400, no event;
* Resend refuses → a FAILED event is recorded *and* a 502 is raised;
* LinkedIn (manual) → a MANUAL SENT event, no network;
* WhatsApp is refused while the flag is off;
* a follow-up never knocks a RESPONDED candidate back to CONTACTED.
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
    OutreachEvent,
)
from app.services import email_sender, outreach

pytestmark = pytest.mark.asyncio

SEND_URL = email_sender.SEND_URL


@pytest.fixture(autouse=True)
def resend_configured(monkeypatch):
    monkeypatch.setattr(email_sender.settings, "resend_api_key", "re_test_key")
    monkeypatch.setattr(email_sender.settings, "resend_from_email", "careers@acme.test")
    monkeypatch.setattr(email_sender.settings, "resend_reply_to", None)


async def _make_link(
    db_session, *, key: str, email: str | None = None, status: str = "NOT_CONTACTED"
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
                is_verified=True,
                confidence_score=0.9,
            )
        )
    link = JobCandidate(
        job_id=job.id,
        candidate_id=profile.id,
        source_channel="XRAY",
        outreach_status=status,
    )
    db_session.add(link)
    await db_session.flush()
    return job, profile, link


async def _events(db_session, link_id: str) -> list[OutreachEvent]:
    rows = await db_session.execute(
        select(OutreachEvent).where(OutreachEvent.job_candidate_id == link_id)
    )
    return list(rows.scalars().all())


async def test_email_send_writes_sent_event_and_advances(db_session, respx_mock):
    job, profile, link = await _make_link(
        db_session, key="k1", email="asha@x.test"
    )
    respx.post(SEND_URL).mock(return_value=Response(200, json={"id": "msg_1"}))

    event = await outreach.send_outreach(
        db_session,
        job_id=job.id,
        candidate_id=profile.id,
        channel="EMAIL",
        subject="Opportunity",
        body="We're hiring.",
    )

    assert event.status == "SENT"
    assert event.channel == "EMAIL"
    assert event.provider == "RESEND"
    assert event.provider_message_id == "msg_1"
    assert event.to_address == "asha@x.test"
    assert event.sent_at is not None
    await db_session.refresh(link)
    assert link.outreach_status == "CONTACTED"
    assert link.outreach_channel == "EMAIL"


async def test_email_without_address_raises_400_and_writes_nothing(db_session):
    job, profile, link = await _make_link(db_session, key="k2", email=None)

    with pytest.raises(outreach.OutreachError) as excinfo:
        await outreach.send_outreach(
            db_session,
            job_id=job.id,
            candidate_id=profile.id,
            channel="EMAIL",
            subject=None,
            body="Body",
        )
    assert excinfo.value.status == 400
    assert await _events(db_session, link.id) == []
    await db_session.refresh(link)
    assert link.outreach_status == "NOT_CONTACTED"


async def test_provider_failure_records_failed_event_and_raises_502(
    db_session, respx_mock
):
    job, profile, link = await _make_link(
        db_session, key="k3", email="asha@x.test"
    )
    respx.post(SEND_URL).mock(
        return_value=Response(422, json={"message": "domain not verified"})
    )

    with pytest.raises(outreach.OutreachError) as excinfo:
        await outreach.send_outreach(
            db_session,
            job_id=job.id,
            candidate_id=profile.id,
            channel="EMAIL",
            subject="Hi",
            body="Body",
        )
    assert excinfo.value.status == 502
    events = await _events(db_session, link.id)
    assert len(events) == 1
    assert events[0].status == "FAILED"
    assert "not verified" in (events[0].error or "")
    # The failed attempt must not advance the funnel.
    await db_session.refresh(link)
    assert link.outreach_status == "NOT_CONTACTED"


async def test_linkedin_manual_writes_manual_sent_event(db_session):
    job, profile, link = await _make_link(db_session, key="k4")

    event = await outreach.send_outreach(
        db_session,
        job_id=job.id,
        candidate_id=profile.id,
        channel="LINKEDIN",
        subject=None,
        body="Hi Asha, saw your profile...",
    )

    assert event.channel == "LINKEDIN"
    assert event.status == "SENT"
    assert event.provider == "MANUAL"
    assert event.provider_message_id is None
    await db_session.refresh(link)
    assert link.outreach_status == "CONTACTED"
    assert link.outreach_channel == "LINKEDIN"


async def test_whatsapp_refused_when_flag_off(db_session, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "whatsapp_enabled", False)
    job, profile, link = await _make_link(db_session, key="k5")

    with pytest.raises(outreach.OutreachError) as excinfo:
        await outreach.send_outreach(
            db_session,
            job_id=job.id,
            candidate_id=profile.id,
            channel="WHATSAPP",
            subject=None,
            body="Hi",
        )
    assert excinfo.value.status == 400
    assert await _events(db_session, link.id) == []


async def test_followup_does_not_regress_responded(db_session):
    job, profile, link = await _make_link(
        db_session, key="k6", status="RESPONDED"
    )

    await outreach.send_outreach(
        db_session,
        job_id=job.id,
        candidate_id=profile.id,
        channel="LINKEDIN",
        subject=None,
        body="Following up...",
    )

    await db_session.refresh(link)
    assert link.outreach_status == "RESPONDED"


async def test_unknown_channel_raises(db_session):
    job, profile, _link = await _make_link(db_session, key="k7")
    with pytest.raises(outreach.OutreachError):
        await outreach.send_outreach(
            db_session,
            job_id=job.id,
            candidate_id=profile.id,
            channel="CARRIER_PIGEON",
            subject=None,
            body="Hi",
        )


async def test_missing_link_raises_404(db_session):
    with pytest.raises(outreach.OutreachError) as excinfo:
        await outreach.send_outreach(
            db_session,
            job_id="no-such-job",
            candidate_id="no-such-candidate",
            channel="LINKEDIN",
            subject=None,
            body="Hi",
        )
    assert excinfo.value.status == 404
