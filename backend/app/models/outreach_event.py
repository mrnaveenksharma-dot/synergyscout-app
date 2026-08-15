"""Outreach events: one row per message we send (or log as sent) to a candidate.

This is the spine of the outreach engine. Every channel writes the same shape:

* **Email** is sent for real via Resend and the row is written with the provider
  message id and ``SENT`` (later ``DELIVERED``/``FAILED`` once webhooks land).
* **LinkedIn** cannot be sent by any tool — the platform has no mechanism — so
  the user sends it by hand and confirms with "I sent it", which writes a
  ``SENT`` row with ``provider="MANUAL"``. That confirmation is what anchors the
  follow-up cadence (3.4): without a real ``sent_at`` the whole schedule drifts
  off the draft time.
* **WhatsApp** first contact needs a pre-approved template and credentials that
  come later, so for now it is a prefilled link the user sends manually — again
  a ``MANUAL`` row.

``direction`` is ``OUTBOUND`` here; ``INBOUND`` is reserved for reply capture
(3.3), so the same table becomes the full conversation timeline.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.job_candidate import JobCandidate

# The channels a message can go out on. EMAIL is automatic; LINKEDIN and
# WHATSAPP are manual-send for now (see the module docstring).
OUTREACH_EVENT_CHANNELS = ("LINKEDIN", "EMAIL", "WHATSAPP")

# OUTBOUND = we contacted them; INBOUND = they replied (reserved for 3.3).
OUTREACH_DIRECTIONS = ("OUTBOUND", "INBOUND")

# DRAFT is written but unsent; SENT left our side; DELIVERED/FAILED come from a
# provider webhook where the channel supports it (email).
OUTREACH_EVENT_STATUSES = ("DRAFT", "SENT", "DELIVERED", "FAILED")


class OutreachEvent(Base):
    """A single sent (or logged-as-sent) message to a candidate within a job."""

    __tablename__ = "outreach_events"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_candidate_id: Mapped[str] = mapped_column(
        ForeignKey("job_candidates.id", ondelete="CASCADE"), index=True
    )

    channel: Mapped[str] = mapped_column(String(20))
    direction: Mapped[str] = mapped_column(String(10), default="OUTBOUND")
    status: Mapped[str] = mapped_column(String(20), default="SENT")

    subject: Mapped[str | None] = mapped_column(String(500))
    body: Mapped[str | None] = mapped_column(Text)
    # The email address or phone number the message went to (email/whatsapp).
    to_address: Mapped[str | None] = mapped_column(String(320))

    # RESEND for a real email send; MANUAL when the user sent it themselves.
    provider: Mapped[str | None] = mapped_column(String(20))
    provider_message_id: Mapped[str | None] = mapped_column(String(200))
    error: Mapped[str | None] = mapped_column(Text)

    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Reserved for multi-user; see migration 0006.
    owner_id: Mapped[str | None] = mapped_column(String(64), index=True)

    job_candidate: Mapped[JobCandidate] = relationship()
