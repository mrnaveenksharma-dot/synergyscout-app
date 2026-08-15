"""Run bookkeeping: the seen-URL ledger and per-run records (4.10a).

Two jobs, both about making a *second* run of the same job cheap and honest:

* ``filter_unseen`` drops discovered records whose URL a previous run already
  saw for this job, and records the genuinely new ones — so a re-run pays one
  index lookup per repeat instead of a fetch + summary + embedding.
* ``start_run`` / ``finalize_run`` write one ``SourcingRun`` row capturing what
  the run cost and produced, and distinguish a full run from one that came up
  short of target (``COMPLETE_UNDER_TARGET``).

Kept out of ``pipeline.py`` so the pipeline reads as the sequence of stages and
the persistence details live in one place.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.urls import canonical_url
from app.models import SourcingRun, SourcingSeenUrl
from app.services import job_state

logger = logging.getLogger(__name__)


async def start_run(
    session: AsyncSession, job_id: str, *, trigger: str = "MANUAL"
) -> SourcingRun:
    """Open a run record. Flushed, not committed — the caller owns the session."""
    run = SourcingRun(job_id=job_id, trigger=trigger, status="RUNNING")
    session.add(run)
    await session.flush()
    return run


async def filter_unseen(
    session: AsyncSession,
    job_id: str,
    records: list[dict[str, Any]],
    *,
    run_id: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Return only records not seen before for this job, recording the new ones.

    Each record's URL is canonicalised the same way discovery and dedupe do, so
    the four shapes of one LinkedIn URL collapse to one ledger entry. A record
    with no usable URL is always kept (it can't be checked, and dropping it would
    lose a candidate); it just isn't ledgered. Returns
    ``(fresh_records, skipped_count)``.
    """
    if not records:
        return [], 0

    seen_rows = await session.execute(
        select(SourcingSeenUrl.url).where(SourcingSeenUrl.job_id == job_id)
    )
    seen: set[str] = set(seen_rows.scalars().all())

    fresh: list[dict[str, Any]] = []
    skipped = 0
    newly_seen: set[str] = set()
    for record in records:
        canonical = canonical_url(record.get("url"))
        if not canonical:
            fresh.append(record)
            continue
        if canonical in seen:
            skipped += 1
            continue
        fresh.append(record)
        # Guard against duplicates within this same batch that dedupe missed.
        if canonical not in newly_seen:
            newly_seen.add(canonical)
            session.add(
                SourcingSeenUrl(
                    job_id=job_id, url=canonical, first_seen_run_id=run_id
                )
            )

    if newly_seen:
        await session.flush()
    if skipped:
        logger.info(
            "seen-URL ledger: %d of %d discovered URLs already seen for job %s — skipped",
            skipped,
            len(records),
            job_id,
        )
    return fresh, skipped


async def finalize_run(
    session: AsyncSession,
    run: SourcingRun | None,
    *,
    target: int,
    internal_pool_hits: int = 0,
    urls_seen: int = 0,
    queries_issued: int = 0,
    api_cost_estimate: float = 0.0,
) -> None:
    """Close the run record: count new candidates and set the terminal status.

    ``new_candidates`` is read from the job's own candidate links rather than
    threaded through the pipeline — the number a recruiter cares about is how
    many people this run put on the job. A run that produced fewer than the
    target is marked ``COMPLETE_UNDER_TARGET`` so a thin run is visible as such
    instead of looking identical to a full one.
    """
    if run is None:
        return
    from app.models import JobCandidate

    total = await session.scalar(
        select(func.count())
        .select_from(JobCandidate)
        .where(JobCandidate.job_id == run.job_id)
    )
    new_candidates = int(total or 0)
    run.new_candidates = new_candidates
    run.internal_pool_hits = internal_pool_hits
    run.urls_seen = urls_seen
    run.queries_issued = queries_issued
    run.api_cost_estimate = api_cost_estimate
    run.status = "COMPLETE" if new_candidates >= target else "COMPLETE_UNDER_TARGET"
    run.finished_at = job_state.utcnow().replace(tzinfo=None)
    await session.flush()


async def fail_active_runs(session: AsyncSession, job_id: str) -> None:
    """Mark any still-RUNNING run for a job as FAILED. Used by the reaper.

    A run record left in RUNNING is the SourcingRun-level version of a job stuck
    in SOURCING: the process died. When the job-state reaper resets the job, this
    resets its open run(s) too, so the runs list doesn't show a run spinning
    forever.
    """
    rows = await session.execute(
        select(SourcingRun).where(
            SourcingRun.job_id == job_id, SourcingRun.status == "RUNNING"
        )
    )
    for run in rows.scalars().all():
        run.status = "FAILED"
        run.finished_at = job_state.utcnow().replace(tzinfo=None)
