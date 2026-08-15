"""Whether a job that claims to be running actually is.

``status`` alone cannot answer this. A pipeline runs as a background task in the
API process (or a Celery worker); if that process is killed — laptop closed,
container restarted, `Ctrl-C` during development — the job's row is left saying
``SOURCING`` with nobody working on it. `POST /sourcing/jobs/{id}/run` then
refuses to start it again with a 409, so the job is stuck permanently and the
only fix is editing the database by hand.

The pipeline therefore stamps ``heartbeat_at`` as it works, and a run whose
heartbeat has gone quiet for longer than the threshold is treated as dead and
may be restarted. This is the whole mechanism: no separate scheduler, no lock
table. The check happens where it matters, on the attempt to start a run, which
is also the only moment anyone cares about the answer.

Threshold sizing matters in both directions. Too short and a genuinely slow step
gets declared dead while it is still running, so two pipelines write to one job.
Too long and the user stares at a stuck progress bar. The pipeline heartbeats at
every progress update, and the slowest gap between two updates is one candidate's
full profile-fetch-and-enrich cycle — several external HTTP calls, each with a
25-second timeout. Ten minutes is comfortably longer than that worst case and
short enough that a dead run clears while the user is still looking at it.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import JobDescription

logger = logging.getLogger(__name__)

# States that assert "a process is working on this right now".
RUNNING_STATES = ("QUEUED", "PARSING", "SOURCING")

STALE_AFTER = timedelta(minutes=10)


def utcnow() -> datetime:
    """Timezone-aware now, for comparison against ``heartbeat_at``.

    Naive datetimes are a real hazard here: the comparison happens between a
    value written by one process and a clock read in another, and mixing naive
    with aware raises at runtime rather than at import.
    """
    return datetime.now(UTC)


def is_stale(job: JobDescription, *, now: datetime | None = None) -> bool:
    """True when the job claims to be running but nothing is driving it.

    A NULL heartbeat on a running job counts as stale. That covers two real
    cases: rows that predate migration 0008, and a run that died between being
    marked ``QUEUED`` by the endpoint and its first heartbeat inside the
    pipeline. Both are genuinely dead, and neither should be unstartable.
    """
    if job.status not in RUNNING_STATES:
        return False
    if job.heartbeat_at is None:
        return True
    heartbeat = job.heartbeat_at
    if heartbeat.tzinfo is None:
        # Belt and braces: a driver or an older row could hand back a naive
        # value, and the subtraction below would raise rather than return False.
        heartbeat = heartbeat.replace(tzinfo=UTC)
    return (now or utcnow()) - heartbeat > STALE_AFTER


def is_running(job: JobDescription, *, now: datetime | None = None) -> bool:
    """True only when the job is running *and* something is still driving it."""
    return job.status in RUNNING_STATES and not is_stale(job, now=now)


async def reap_stale_jobs(session: AsyncSession) -> list[str]:
    """Mark every abandoned run as FAILED. Returns the job ids reaped.

    The staleness check on the trigger endpoint is enough to let the user restart
    one job, but only if they find it and press the button. This sweep is what
    makes the rest of the app honest: the dashboard's "in progress" count, the runs
    list, and the job detail page all read ``status``, and until something rewrites
    it they show work happening that stopped hours ago.

    Called at startup — the restart that just happened is itself the most common
    cause of orphaned runs — and cheap enough to call again on a schedule. It
    commits, because it owns this session; nothing else is sharing it.
    """
    now = utcnow()
    result = await session.execute(
        select(JobDescription).where(JobDescription.status.in_(RUNNING_STATES))
    )
    reaped: list[str] = []
    for job in result.scalars().all():
        if not is_stale(job, now=now):
            continue
        job.status = "FAILED"
        job.error_message = (
            "This run stopped before it finished — the app was closed or restarted "
            "while it was working. Press Run again to start it over."
        )
        job.heartbeat_at = None
        # Close any SourcingRun row this job left open, so the runs list doesn't
        # show a run spinning forever. Imported here rather than at module top to
        # avoid a cycle (run_records imports this module).
        from app.services import run_records

        await run_records.fail_active_runs(session, job.id)
        reaped.append(job.id)
    if reaped:
        await session.commit()
        logger.info("reaped %d abandoned sourcing run(s): %s", len(reaped), ", ".join(reaped))
    return reaped
