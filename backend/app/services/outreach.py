"""Outreach send flow (3.2): turn a draft into a real, tracked message.

The channel table (3.1) decides what "send" means:

* **EMAIL** — fully automatic. We send through Resend and write a ``SENT``
  ``OutreachEvent`` with the provider message id (or ``FAILED`` with the reason).
* **LINKEDIN / WHATSAPP** — cannot be sent by any tool. The frontend gives the
  user a prefilled link / copyable text; the user sends it by hand and then
  confirms with "I sent it", which writes a ``MANUAL`` ``SENT`` event. That
  confirmation is what anchors the follow-up cadence — scheduling from the draft
  time instead would let the whole sequence drift.

Either way the candidate's ``outreach_status`` advances to ``CONTACTED`` and the
channel is recorded, so the funnel and the timeline stay in step.

Kept out of the endpoint so the send rules live in one place and can be unit
tested without HTTP.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import CandidateProfile, JobCandidate, OutreachEvent
from app.services import email_sender

logger = logging.getLogger(__name__)

# Channels we can send for the user vs. channels the user sends by hand.
AUTOMATIC_CHANNELS = frozenset({"EMAIL"})
MANUAL_CHANNELS = frozenset({"LINKEDIN", "WHATSAPP"})


class OutreachError(Exception):
    """A send could not proceed — carries a human-readable reason and a status.

    ``status`` mirrors an HTTP code so the endpoint can translate it without
    re-deciding: 400 for a bad request (no email on file), 404 for a missing
    link, 502 when a downstream provider refused the send.
    """

    def __init__(self, message: str, *, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _best_email(profile: CandidateProfile) -> str | None:
    """The address to send to: a verified one if we have it, else the most
    confident unverified one. Returns None when there is nothing to send to."""
    with_email = [c for c in profile.contacts if c.email]
    if not with_email:
        return None
    with_email.sort(
        key=lambda c: (c.is_verified, c.confidence_score or 0.0), reverse=True
    )
    return with_email[0].email


async def _load_link(
    session: AsyncSession, job_id: str, candidate_id: str
) -> JobCandidate:
    link = (
        await session.execute(
            select(JobCandidate)
            .options(
                selectinload(JobCandidate.candidate).selectinload(
                    CandidateProfile.contacts
                )
            )
            .where(
                JobCandidate.job_id == job_id,
                JobCandidate.candidate_id == candidate_id,
            )
        )
    ).scalars().first()
    if link is None:
        raise OutreachError("Candidate is not linked to this job.", status=404)
    return link


async def send_outreach(
    session: AsyncSession,
    *,
    job_id: str,
    candidate_id: str,
    channel: str,
    subject: str | None,
    body: str,
) -> OutreachEvent:
    """Send (email) or log-as-sent (LinkedIn/WhatsApp) one outbound message.

    Writes an ``OutreachEvent`` and advances the candidate's outreach status.
    Raises ``OutreachError`` (never a bare exception) when it can't proceed, so
    the endpoint returns a clean 4xx/502 with the reason.
    """
    channel = channel.upper()
    if channel in AUTOMATIC_CHANNELS:
        return await _send_email(session, job_id, candidate_id, subject, body)
    if channel in MANUAL_CHANNELS:
        return await _log_manual(session, job_id, candidate_id, channel, subject, body)
    raise OutreachError(f"Unknown outreach channel: {channel}")


async def _send_email(
    session: AsyncSession,
    job_id: str,
    candidate_id: str,
    subject: str | None,
    body: str,
) -> OutreachEvent:
    config_error = email_sender.email_config_error()
    if config_error:
        raise OutreachError(config_error, status=400)

    link = await _load_link(session, job_id, candidate_id)
    to_address = _best_email(link.candidate)
    if not to_address:
        raise OutreachError(
            "No email address on file for this candidate — reach out on LinkedIn "
            "and ask for one first.",
            status=400,
        )
    subject = (subject or "").strip() or f"Opportunity: {link.candidate.full_name}"

    result = await email_sender.send_email(to=to_address, subject=subject, body=body)
    if not result.get("ok"):
        # Record the failure so the timeline shows the attempt and its reason,
        # then surface it as a 502 (the provider refused, not the caller).
        event = OutreachEvent(
            job_candidate_id=link.id,
            channel="EMAIL",
            direction="OUTBOUND",
            status="FAILED",
            subject=subject,
            body=body,
            to_address=to_address,
            provider="RESEND",
            error=str(result.get("error") or "unknown error"),
        )
        session.add(event)
        await session.flush()
        raise OutreachError(str(result.get("error") or "Email send failed."), status=502)

    event = OutreachEvent(
        job_candidate_id=link.id,
        channel="EMAIL",
        direction="OUTBOUND",
        status="SENT",
        subject=subject,
        body=body,
        to_address=to_address,
        provider="RESEND",
        provider_message_id=result.get("message_id") or None,
        sent_at=_now(),
    )
    session.add(event)
    _mark_contacted(link, "EMAIL")
    await _enroll(session, link, channel="EMAIL", sent_at=event.sent_at)
    await session.flush()
    return event


async def _log_manual(
    session: AsyncSession,
    job_id: str,
    candidate_id: str,
    channel: str,
    subject: str | None,
    body: str,
) -> OutreachEvent:
    if channel == "WHATSAPP" and not _whatsapp_enabled():
        raise OutreachError("WhatsApp outreach is not enabled yet.", status=400)
    link = await _load_link(session, job_id, candidate_id)
    event = OutreachEvent(
        job_candidate_id=link.id,
        channel=channel,
        direction="OUTBOUND",
        status="SENT",
        subject=(subject or None),
        body=body,
        provider="MANUAL",
        sent_at=_now(),
    )
    session.add(event)
    _mark_contacted(link, channel)
    await _enroll(session, link, channel=channel, sent_at=event.sent_at)
    await session.flush()
    return event


async def _enroll(
    session: AsyncSession, link: JobCandidate, *, channel: str, sent_at
) -> None:
    """Advance the follow-up cadence after a real send.

    Imported lazily to avoid a cycle: cadence.process_due re-enters
    send_outreach for auto email follow-ups. A cadence failure must never sink
    the send itself, so it is logged and swallowed — the message still went out.
    """
    from app.services import cadence

    try:
        await cadence.record_send(session, link, channel=channel, sent_at=sent_at)
    except Exception:  # cadence is best-effort next to the send itself
        logger.exception("failed to enroll link %s in follow-up cadence", link.id)


def _mark_contacted(link: JobCandidate, channel: str) -> None:
    """Advance the funnel once, without clobbering later states.

    A reply may already have moved the candidate to RESPONDED/INTERESTED; a
    follow-up send must not knock them back to CONTACTED. Only the untouched
    NOT_CONTACTED state is advanced.
    """
    if link.outreach_status == "NOT_CONTACTED":
        link.outreach_status = "CONTACTED"
    link.outreach_channel = channel


def _whatsapp_enabled() -> bool:
    from app.core.config import get_settings

    return bool(get_settings().whatsapp_enabled)
