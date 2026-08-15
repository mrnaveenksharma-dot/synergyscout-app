"""Sourcing run history: real run records for the "Sourcing runs" screen (4.10a)."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models import JobDescription, SourcingRun

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("")
async def list_runs(limit: int = 50, db: AsyncSession = Depends(get_db)) -> dict:
    """Most recent sourcing runs, newest first, with their job's title.

    Until now the "Sourcing runs" screen derived fake rows from the jobs list;
    this returns the real ``SourcingRun`` records so a re-run's cost and yield
    (and whether it came up short of target) are visible.
    """
    limit = max(1, min(limit, 200))
    rows = (
        await db.execute(
            select(SourcingRun, JobDescription.title)
            .join(JobDescription, JobDescription.id == SourcingRun.job_id)
            .order_by(SourcingRun.started_at.desc())
            .limit(limit)
        )
    ).all()

    items = [
        {
            "id": run.id,
            "job_id": run.job_id,
            "job_title": title,
            "trigger": run.trigger,
            "status": run.status,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "queries_issued": run.queries_issued,
            "urls_seen": run.urls_seen,
            "new_candidates": run.new_candidates,
            "internal_pool_hits": run.internal_pool_hits,
        }
        for run, title in rows
    ]
    return {"items": items, "total": len(items)}
