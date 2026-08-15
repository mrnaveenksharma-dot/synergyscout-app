"""Follow-up enrollments: the state machine behind the outreach cadence (3.4).

The opener is sent by hand (LinkedIn) or by us (email). From that moment a
candidate is *enrolled* in a follow-up sequence, and this row is the single
source of truth for "who is due for what, next, and on which channel".

Why a row and not a cron guess: response rates flatten after three follow-ups,
and every step must say something new, so the schedule has to be anchored to the
real send time (see ``OutreachEvent.sent_at``) rather than the draft time — a
drifting cadence is worse than none. This row carries ``next_send_at`` so a beat
tick can claim exactly the due ones with ``FOR UPDATE SKIP LOCKED``.

Stop rules live here because they matter more than the copy:

* any reply pauses/stops the sequence (``STOPPED`` with reason ``REPLIED``);
* a "no" stops it permanently (``DECLINED``);
* never more than three follow-ups (``COMPLETED`` after the last step);
* never two jobs chasing the same person at once (``SUPERSEDED`` — enforced by
  the enroller, not the sender).

``channel`` is the working channel. LinkedIn can't be auto-sent, so a due
LinkedIn step is surfaced to the user as a task; email steps send themselves.
After two silent LinkedIn attempts we switch to a verified email if one exists.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.job_candidate import JobCandidate

# ACTIVE = due steps will fire; PAUSED = held (e.g. awaiting a manual LinkedIn
# send); STOPPED = ended early (reply/decline/superseded); COMPLETED = ran out
# of steps without a reply.
ENROLLMENT_STATES = ("ACTIVE", "PAUSED", "STOPPED", "COMPLETED")

# Why a sequence ended, for analytics and to keep "stopped on a no" permanent.
STOP_REASONS = ("REPLIED", "DECLINED", "MAX_STEPS", "MANUAL", "SUPERSEDED")


class OutreachEnrollment(Base):
    """One candidate's position in the follow-up cadence for one job."""

    __tablename__ = "outreach_enrollments"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    # One enrollment per job-candidate link; re-enrolling reuses the row.
    job_candidate_id: Mapped[str] = mapped_column(
        ForeignKey("job_candidates.id", ondelete="CASCADE"), unique=True, index=True
    )

    state: Mapped[str] = mapped_column(String(16), default="ACTIVE")
    # 0 = only the opener has gone out; the number of follow-ups already sent.
    step_index: Mapped[int] = mapped_column(Integer, default=0)
    # When the next follow-up is due. NULL once the sequence ends.
    next_send_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    channel: Mapped[str] = mapped_column(String(20), default="LINKEDIN")
    stop_reason: Mapped[str | None] = mapped_column(String(20))

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # Reserved for multi-user; see migration 0006.
    owner_id: Mapped[str | None] = mapped_column(String(64), index=True)

    job_candidate: Mapped[JobCandidate] = relationship()
