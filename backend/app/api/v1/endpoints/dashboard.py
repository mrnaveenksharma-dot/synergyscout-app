"""Dashboard overview: cross-job funnel, attention queue, provider/runs health."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models import CandidateProfile, ContactInfo, JobCandidate, JobDescription
from app.models.job_candidate import (
    OUTREACH_STATUSES,
    PIPELINE_STAGES,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

ACTIVE_JOB_STATUSES = ("QUEUED", "PARSING", "SOURCING")


@router.get("/overview")
async def dashboard_overview(db: AsyncSession = Depends(get_db)) -> dict:
    """Cross-job view for the command center dashboard."""
    jobs = (
        await db.execute(select(JobDescription).order_by(JobDescription.created_at.desc()))
    ).scalars().all()

    stages = {stage: 0 for stage in PIPELINE_STAGES}
    outreach = {status: 0 for status in OUTREACH_STATUSES}
    job_rows: list[dict] = []
    attention: list[dict] = []
    active_runs = 0

    for job in jobs:
        row = (
            await db.execute(
                select(JobCandidate.stage, func.count())
                .where(JobCandidate.job_id == job.id)
                .group_by(JobCandidate.stage)
            )
        ).all()
        job_stages = {stage: 0 for stage in PIPELINE_STAGES}
        for stage, count in row:
            if stage in job_stages:
                job_stages[stage] = count
        for stage, count in job_stages.items():
            stages[stage] += count

        outreach_row = (
            await db.execute(
                select(JobCandidate.outreach_status, func.count())
                .where(JobCandidate.job_id == job.id)
                .group_by(JobCandidate.outreach_status)
            )
        ).all()
        job_outreach = {status: 0 for status in OUTREACH_STATUSES}
        for status, count in outreach_row:
            if status in job_outreach:
                job_outreach[status] = count
        for status, count in job_outreach.items():
            outreach[status] += count

        if job.status in ACTIVE_JOB_STATUSES:
            active_runs += 1
        if job.status == "FAILED":
            attention.append(
                {
                    "job_id": job.id,
                    "job_title": job.title,
                    "reason": "Sourcing failed",
                    "detail": job.error_message or "No error detail recorded.",
                    "tone": "red",
                }
            )
        elif job.status in ACTIVE_JOB_STATUSES:
            attention.append(
                {
                    "job_id": job.id,
                    "job_title": job.title,
                    "reason": f"Sourcing in progress ({job.progress}%)",
                    "detail": "Pipeline is still running — check the Sourcing tab.",
                    "tone": "blue",
                }
            )
        elif job.status == "COMPLETE":
            ready_to_screen = job_stages["SOURCED"]
            ready_to_outreach = job_stages["SCREENING"]
            if ready_to_screen > 0:
                attention.append(
                    {
                        "job_id": job.id,
                        "job_title": job.title,
                        "reason": f"{ready_to_screen} candidate(s) ready to screen",
                        "detail": "Move them into Screening to keep the funnel moving.",
                        "tone": "amber",
                    }
                )
            elif ready_to_outreach > 0:
                attention.append(
                    {
                        "job_id": job.id,
                        "job_title": job.title,
                        "reason": f"{ready_to_outreach} candidate(s) ready for outreach",
                        "detail": "Draft and send LinkedIn messages from the Outreach tab.",
                        "tone": "green",
                    }
                )

        job_rows.append(
            {
                "id": job.id,
                "title": job.title,
                "status": job.status,
                "progress": job.progress,
                "candidate_count": sum(job_stages.values()),
                "stages": job_stages,
            }
        )

    verified_contacts = await db.scalar(
        select(func.count())
        .select_from(ContactInfo)
        .join(CandidateProfile, CandidateProfile.id == ContactInfo.candidate_id)
        .join(JobCandidate, JobCandidate.candidate_id == CandidateProfile.id)
        .where(ContactInfo.is_verified.is_(True), ContactInfo.email.is_not(None))
    ) or 0

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "totals": {
            "candidates": sum(stages.values()),
            "stages": stages,
            "outreach": outreach,
            "verified_contacts": int(verified_contacts),
            "active_runs": active_runs,
            "jobs": len(jobs),
        },
        "jobs": job_rows,
        "attention": attention,
    }


@router.get("/stats")
async def dashboard_stats(db: AsyncSession = Depends(get_db)) -> dict:
    """Aggregate metrics for the reports page (active jobs, candidates, verified contacts, avg fit)."""
    active_jobs = await db.scalar(
        select(func.count())
        .select_from(JobDescription)
        .where(JobDescription.status.in_(ACTIVE_JOB_STATUSES))
    ) or 0

    total_candidates = await db.scalar(select(func.count()).select_from(JobCandidate)) or 0

    verified_contacts = (
        await db.scalar(
            select(func.count())
            .select_from(ContactInfo)
            .join(CandidateProfile, CandidateProfile.id == ContactInfo.candidate_id)
            .join(JobCandidate, JobCandidate.candidate_id == CandidateProfile.id)
            .where(ContactInfo.is_verified.is_(True), ContactInfo.email.is_not(None))
        )
        or 0
    )

    avg_fit = await db.scalar(select(func.avg(CandidateProfile.fit_score))) or 0

    return {
        "activeJobs": int(active_jobs),
        "totalCandidates": int(total_candidates),
        "verifiedContacts": int(verified_contacts),
        "avgFitScore": round(float(avg_fit), 1),
    }