"""Sourcing endpoints: trigger the pipeline and read live progress."""

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models import JobCandidate, JobDescription
from app.schemas.common import SourcingStatus
from app.services import job_state
from app.services.pipeline import run_pipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/sourcing", tags=["sourcing"])


@router.post("/jobs/{job_id}/run", response_model=SourcingStatus)
async def trigger_sourcing(
    job_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Kick off the sourcing pipeline for a job as a background task."""
    job = await db.get(JobDescription, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job_state.is_running(job):
        raise HTTPException(status_code=409, detail="Pipeline already running")
    if job_state.is_stale(job):
        # It says SOURCING but its heartbeat stopped, so the process running it is
        # gone — killed, restarted, or the laptop slept. Previously this state was
        # permanent: the status never changed on its own, so every retry got a 409
        # and the job could only be rescued by editing the database. Restarting it
        # is now the correct response, and is safe because the dead process is not
        # coming back to write to the same row.
        logger.warning(
            "job %s was stuck in %s with a stale heartbeat (%s) — restarting it",
            job_id,
            job.status,
            job.heartbeat_at,
        )

    job.status = "QUEUED"
    job.progress = 0
    job.error_message = None
    # Stamped now rather than left NULL: between this commit and the pipeline's
    # first heartbeat there is a window where the run is genuinely alive but has
    # not reported yet, and a NULL heartbeat reads as stale, which would let a
    # second click start a duplicate run.
    job.heartbeat_at = job_state.utcnow()
    await db.commit()

    background_tasks.add_task(_run_with_session, job_id)
    return {"job_id": job_id, "status": "QUEUED", "progress": 0, "candidates_found": 0}


async def _run_with_session(job_id: str) -> None:
    """Open a fresh session for the background pipeline run."""
    from app.core.database import SessionLocal

    async with SessionLocal() as session:
        await run_pipeline(session, job_id)


@router.get("/jobs/{job_id}/status", response_model=SourcingStatus)
async def sourcing_status(job_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    job = await db.get(JobDescription, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    count = await db.scalar(
        select(func.count())
        .select_from(JobCandidate)
        .where(JobCandidate.job_id == job_id)
    )
    return {
        "job_id": job_id,
        "status": job.status,
        "progress": job.progress,
        "candidates_found": count or 0,
        "error_message": job.error_message,
        # Reported rather than inferred client-side: the frontend polls this and
        # would otherwise show a progress bar that never moves, with no way to tell
        # the user that pressing Run again is the fix.
        "stalled": job_state.is_stale(job),
    }
