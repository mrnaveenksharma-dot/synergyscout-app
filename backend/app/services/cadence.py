"""Follow-up cadence engine (3.4): decide who is due for what, next.

The opener is just the first touch. Response rates come from disciplined
follow-up, but only up to a point — after three the reply rate flattens and you
start to annoy people. So the whole cadence is three follow-ups, each anchored
to the *real* send time of the previous message (``OutreachEvent.sent_at``), not
the draft time, or the schedule drifts.

One :class:`~app.models.outreach_enrollment.OutreachEnrollment` row per
job-candidate link is the state machine. :func:`record_send` moves it forward
every time a message actually goes out (opener or follow-up, by us or by hand).
:func:`record_reply` stops it. A beat tick calls :func:`process_due` for each row
whose ``next_send_at`` has passed.

Rules that matter more than the copy:

* stop on any reply; stop *permanently* on a "no";
* never more than ``followup_max_steps`` follow-ups;
* never let two jobs chase the same person at once (superseding);
* a channel switch beats repetition — after ``followup_switch_to_email_after``
  silent LinkedIn attempts, move to a verified email if one exists.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models import (
    CandidateProfile,
    JobCandidate,
    JobDescription,
    OutreachEnrollment,
    OutreachEvent,
)

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _delays_hours() -> list[int]:
    """Parse ``FOLLOWUP_DELAYS_HOURS`` ("72,168,336") into a list of ints.

    Each value is the gap from the *previous* send to the next follow-up. A
    malformed entry is skipped rather than crashing the whole cadence.
    """
    raw = get_settings().followup_delays_hours or ""
    out: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(int(part))
        except ValueError:
            logger.warning("ignoring non-integer followup delay %r", part)
    return out


def _max_steps() -> int:
    # The schedule can never run longer than the number of delays we were given.
    return min(int(get_settings().followup_max_steps), len(_delays_hours()))


def _schedule(step_index: int, anchor: datetime) -> datetime | None:
    """When the follow-up *after* ``step_index`` sends is due, or None if done.

    ``step_index`` is how many messages have gone out counting from 0 for the
    opener: 0 after the opener, 1 after the first follow-up, and so on. The next
    follow-up uses ``delays[step_index]`` hours from ``anchor`` (the real send
    time). Once we've reached the cap there is nothing left to schedule.
    """
    delays = _delays_hours()
    if step_index >= _max_steps() or step_index >= len(delays):
        return None
    return anchor + timedelta(hours=delays[step_index])


async def _stop_other_enrollments(
    session: AsyncSession, *, candidate_id: str, keep_link_id: str
) -> None:
    """Never let two jobs chase the same person at once.

    When a new opener goes out for a candidate, any live enrollment that person
    has for a *different* job is superseded. Matched through the job_candidate
    link, so it spans jobs.
    """
    others = (
        await session.execute(
            select(OutreachEnrollment)
            .join(
                JobCandidate,
                JobCandidate.id == OutreachEnrollment.job_candidate_id,
            )
            .where(
                JobCandidate.candidate_id == candidate_id,
                OutreachEnrollment.job_candidate_id != keep_link_id,
                OutreachEnrollment.state.in_(("ACTIVE", "PAUSED")),
            )
        )
    ).scalars().all()
    for other in others:
        other.state = "STOPPED"
        other.stop_reason = "SUPERSEDED"
        other.next_send_at = None


async def record_send(
    session: AsyncSession,
    link: JobCandidate,
    *,
    channel: str,
    sent_at: datetime,
) -> OutreachEnrollment:
    """Advance the cadence after a message actually went out.

    Unifies three cases behind one call: the opener (no enrollment yet), a
    manual LinkedIn follow-up the user just confirmed, and an auto email
    follow-up the beat tick sent. Creates the row on the opener (and supersedes
    the candidate's other live cadences), otherwise bumps ``step_index`` and
    reschedules — or marks the sequence ``COMPLETED`` once the follow-ups run
    out.
    """
    enrollment = (
        await session.execute(
            select(OutreachEnrollment).where(
                OutreachEnrollment.job_candidate_id == link.id
            )
        )
    ).scalars().first()

    if enrollment is None:
        await _stop_other_enrollments(
            session, candidate_id=link.candidate_id, keep_link_id=link.id
        )
        enrollment = OutreachEnrollment(
            job_candidate_id=link.id,
            state="ACTIVE",
            step_index=0,
            channel=channel,
            owner_id=link.owner_id,
        )
        session.add(enrollment)
        step_index = 0
    else:
        # A reply already ended it permanently — a late manual send shouldn't
        # revive a stopped/declined sequence.
        if enrollment.state in ("STOPPED", "COMPLETED"):
            return enrollment
        step_index = enrollment.step_index + 1
        enrollment.step_index = step_index
        enrollment.channel = channel

    next_at = _schedule(step_index, sent_at)
    if next_at is None:
        enrollment.state = "COMPLETED"
        enrollment.stop_reason = "MAX_STEPS"
        enrollment.next_send_at = None
    else:
        enrollment.state = "ACTIVE"
        enrollment.next_send_at = next_at
    await session.flush()
    return enrollment


async def record_reply(
    session: AsyncSession, link: JobCandidate, *, declined: bool
) -> None:
    """A reply stops the chase. A "no" stops it for good.

    Either way ``next_send_at`` is cleared so the beat tick never picks it up
    again. ``DECLINED`` is kept distinct from ``REPLIED`` so a later manual send
    can refuse to revive a hard no.
    """
    enrollment = (
        await session.execute(
            select(OutreachEnrollment).where(
                OutreachEnrollment.job_candidate_id == link.id
            )
        )
    ).scalars().first()
    if enrollment is None or enrollment.state in ("STOPPED", "COMPLETED"):
        return
    enrollment.state = "STOPPED"
    enrollment.stop_reason = "DECLINED" if declined else "REPLIED"
    enrollment.next_send_at = None
    await session.flush()


async def claim_due(
    session: AsyncSession, *, now: datetime | None = None, limit: int = 50
) -> list[OutreachEnrollment]:
    """Claim due enrollments for this worker with ``FOR UPDATE SKIP LOCKED``.

    Two beat ticks (or two workers) can run at once; the row lock plus SKIP
    LOCKED means each due enrollment is handed to exactly one of them and the
    other simply moves on rather than blocking or double-sending.
    """
    now = now or _now()
    rows = (
        await session.execute(
            select(OutreachEnrollment)
            .where(
                OutreachEnrollment.state == "ACTIVE",
                OutreachEnrollment.next_send_at.is_not(None),
                OutreachEnrollment.next_send_at <= now,
            )
            .order_by(OutreachEnrollment.next_send_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    ).scalars().all()
    return list(rows)


async def _load_link(
    session: AsyncSession, link_id: str
) -> JobCandidate | None:
    return (
        await session.execute(
            select(JobCandidate)
            .options(
                selectinload(JobCandidate.candidate).selectinload(
                    CandidateProfile.contacts
                )
            )
            .where(JobCandidate.id == link_id)
        )
    ).scalars().first()


def _verified_email(profile: CandidateProfile) -> str | None:
    verified = [c for c in profile.contacts if c.email and c.is_verified]
    if not verified:
        return None
    verified.sort(key=lambda c: c.confidence_score or 0.0, reverse=True)
    return verified[0].email


async def process_due(
    session: AsyncSession, enrollment: OutreachEnrollment
) -> OutreachEvent | None:
    """Fire one due follow-up, or hand it back to the user when we can't.

    Email steps send themselves via :mod:`app.services.outreach`. A LinkedIn
    step can't be auto-sent, so after ``followup_switch_to_email_after`` silent
    attempts we switch to a verified email if one exists; otherwise the row is
    ``PAUSED`` and surfaced to the user as a task ("follow-up due") rather than
    silently retried every tick.
    """
    # Imported here to avoid a cycle: outreach imports nothing from cadence, and
    # send_outreach re-enters record_send below.
    from app.services import cadence_draft, outreach

    link = await _load_link(session, enrollment.job_candidate_id)
    if link is None:  # link deleted under us — retire the enrollment.
        enrollment.state = "STOPPED"
        enrollment.stop_reason = "SUPERSEDED"
        enrollment.next_send_at = None
        await session.flush()
        return None

    channel = enrollment.channel
    attempts_so_far = enrollment.step_index + 1  # opener counts as the first
    switch_after = int(get_settings().followup_switch_to_email_after)
    if channel == "LINKEDIN" and attempts_so_far >= switch_after:
        email = _verified_email(link.candidate)
        if email:
            channel = "EMAIL"

    if channel != "EMAIL":
        # Manual channel: nothing to auto-send. Pause so it stops being claimed
        # and shows up as a task; the user's "I sent it" resumes it.
        enrollment.state = "PAUSED"
        await session.flush()
        return None

    job = await session.get(JobDescription, link.job_id)
    body, subject = await cadence_draft.followup_draft(
        job, link.candidate, step=enrollment.step_index + 1
    )
    try:
        event = await outreach.send_outreach(
            session,
            job_id=link.job_id,
            candidate_id=link.candidate_id,
            channel="EMAIL",
            subject=subject,
            body=body,
        )
    except outreach.OutreachError as exc:
        # A provider refusal shouldn't wedge the sequence forever; pause it so a
        # human can look rather than hammering the provider every tick.
        logger.warning(
            "follow-up send failed for enrollment %s: %s", enrollment.id, exc.message
        )
        enrollment.state = "PAUSED"
        await session.flush()
        return None
    return event
