"""Celery task wrappers around the asyncio pipeline.

Each task opens its own DB session, since Celery workers don't share the
request-scoped sessions used by FastAPI.
"""

import asyncio
import logging

from app.core.database import SessionLocal
from app.services.pipeline import run_pipeline
from app.tasks.celery_app import celery

logger = logging.getLogger(__name__)


@celery.task(name="synergyscout.sourcing.run", bind=True, max_retries=2)
def sourcing_run(self, job_id: str) -> None:
    """Durable wrapper that runs the sourcing pipeline for a job."""
    try:
        asyncio.run(_run_in_session(job_id))
    except Exception as exc:
        logger.exception("celery sourcing task failed for job %s", job_id)
        raise self.retry(exc=exc, countdown=10)


async def _run_in_session(job_id: str) -> None:
    async with SessionLocal() as session:
        await run_pipeline(session, job_id)
