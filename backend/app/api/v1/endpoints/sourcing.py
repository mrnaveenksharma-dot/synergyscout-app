"""Sourcing endpoints: trigger the pipeline and read live progress."""

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models import JobCandidate, JobDescription
from app.schemas.common import SourcingStatus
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
    if job.status in ("PARSING", "SOURCING"):
        raise HTTPException(status_code=409, detail="Pipeline already running")

    job.status = "QUEUED"
    job.progress = 0
    job.error_message = None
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
    }
