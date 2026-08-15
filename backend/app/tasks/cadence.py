"""Celery Beat task: fire the follow-up cadence (3.4).

A single periodic task claims due enrollments with ``FOR UPDATE SKIP LOCKED``
and processes each one. Kept tiny and idempotent: claiming and sending happen
inside one transaction per tick, and SKIP LOCKED means overlapping ticks never
double-send.

In local/dev mode there is no beat process; the cadence still advances on every
manual "I sent it" (which reschedules the next step). The auto-send of email
follow-ups is what the beat adds in production.
"""

import asyncio
import logging

from app.core.database import SessionLocal
from app.services import cadence
from app.tasks.celery_app import celery

logger = logging.getLogger(__name__)


@celery.task(name="synergyscout.cadence.tick")
def cadence_tick() -> int:
    """Process all follow-ups due right now. Returns how many were handled."""
    return asyncio.run(_tick())


async def _tick() -> int:
    handled = 0
    async with SessionLocal() as session:
        due = await cadence.claim_due(session)
        for enrollment in due:
            try:
                await cadence.process_due(session, enrollment)
                handled += 1
            except Exception:
                logger.exception(
                    "cadence tick failed for enrollment %s", enrollment.id
                )
        await session.commit()
    if handled:
        logger.info("cadence tick handled %d follow-up(s)", handled)
    return handled
