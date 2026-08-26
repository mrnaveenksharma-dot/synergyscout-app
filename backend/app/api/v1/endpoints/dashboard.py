"""Dashboard overview: cross-job funnel, attention queue, provider/runs health."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models import (
    CandidateProfile,
    ContactInfo,
    JobCandidate,
    JobDescription,
    OutreachEnrollment,
)
from app.models.job_candidate import (
    OUTREACH_STATUSES,
    PIPELINE_STAGES,
)
from app.models.sourcing_run import SourcingRun

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

ACTIVE_JOB_STATUSES = ("QUEUED", "PARSING", "SOURCING")

# Statuses that mean the candidate answered and is waiting on a human decision.
REPLY_STATUSES = ("RESPONDED", "INTERESTED")

# How many rows to surface per queue section so the dashboard stays a worklist,
# not a data dump. The counts in the response are the true totals.
QUEUE_LIMIT = 50


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _today_start() -> datetime:
    """Midnight (UTC) today, naive — matches the naive DateTime columns."""
    now = _now()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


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

    # Count DISTINCT candidates who have at least one verified email — the exact
    # same definition the talent-pool "Outreach-Ready" filter uses
    # (candidates.list_candidates has_verified_email), so the tile number the
    # user clicks equals the number of people they land on.
    verified_contacts = await db.scalar(
        select(func.count(func.distinct(CandidateProfile.id)))
        .select_from(CandidateProfile)
        .join(ContactInfo)
        .where(ContactInfo.is_verified.is_(True), ContactInfo.email.is_not(None))
    ) or 0

    # Trend deltas for the metric tiles: what changed since midnight today.
    today = _today_start()
    sourced_today = await db.scalar(
        select(func.count())
        .select_from(JobCandidate)
        .where(JobCandidate.created_at >= today)
    ) or 0
    verified_today = await db.scalar(
        select(func.count(func.distinct(ContactInfo.candidate_id)))
        .select_from(ContactInfo)
        .where(
            ContactInfo.is_verified.is_(True),
            ContactInfo.email.is_not(None),
            ContactInfo.created_at >= today,
        )
    ) or 0

    # Honest run-level feed: real SourcingRun rows, newest first. RUNNING first
    # so live work is at the top, then the most recent finished runs for context.
    run_rows = (
        await db.execute(
            select(SourcingRun, JobDescription.title)
            .join(JobDescription, JobDescription.id == SourcingRun.job_id)
            .order_by(
                (SourcingRun.status == "RUNNING").desc(),
                SourcingRun.started_at.desc(),
            )
            .limit(8)
        )
    ).all()
    run_feed = [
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
            "api_cost_estimate": run.api_cost_estimate,
        }
        for run, title in run_rows
    ]

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "totals": {
            "candidates": sum(stages.values()),
            "stages": stages,
            "outreach": outreach,
            "verified_contacts": int(verified_contacts),
            "active_runs": active_runs,
            "jobs": len(jobs),
            "sourced_today": int(sourced_today),
            "verified_today": int(verified_today),
        },
        "jobs": job_rows,
        "attention": attention,
        "runs": run_feed,
    }


@router.get("/queue")
async def dashboard_queue(db: AsyncSession = Depends(get_db)) -> dict:
    """The Today worklist: which *person* needs something, in priority order.

    Three sections, most urgent first:

    1. **Replies to act on** — candidates who answered (RESPONDED/INTERESTED) and
       are waiting on a human decision. Nothing matters more than a live reply.
    2. **Follow-ups due** — cadence enrollments that need a hand: a LinkedIn step
       we can't auto-send (``PAUSED``) or an email step already past its send time
       (``ACTIVE`` with ``next_send_at`` in the past). Automatic email steps that
       aren't due yet stay off the list — they'll fire themselves.
    3. **New candidates** — freshly sourced people (stage ``SOURCED``) from the
       latest runs, newest first, so overnight results have somewhere to land.

    Each row carries enough to render a line and deep-link straight to the person
    on their job page. Counts are true totals; the lists are capped at
    ``QUEUE_LIMIT``.
    """
    now = _now()

    # 1. Replies waiting on a decision.
    replies_stmt = (
        select(JobCandidate, CandidateProfile, JobDescription)
        .join(CandidateProfile, CandidateProfile.id == JobCandidate.candidate_id)
        .join(JobDescription, JobDescription.id == JobCandidate.job_id)
        .where(JobCandidate.outreach_status.in_(REPLY_STATUSES))
        .order_by(JobCandidate.created_at.desc())
    )
    reply_rows = (await db.execute(replies_stmt.limit(QUEUE_LIMIT))).all()
    replies = [
        {
            "job_id": jc.job_id,
            "job_title": job.title,
            "candidate_id": jc.candidate_id,
            "candidate_name": prof.full_name,
            "headline": prof.headline,
            "outreach_status": jc.outreach_status,
            "outreach_channel": jc.outreach_channel,
        }
        for jc, prof, job in reply_rows
    ]
    replies_total = await db.scalar(
        select(func.count())
        .select_from(JobCandidate)
        .where(JobCandidate.outreach_status.in_(REPLY_STATUSES))
    ) or 0

    # 2. Follow-ups that need a hand: paused (manual) or past-due email steps.
    due_filter = OutreachEnrollment.state == "PAUSED"
    due_filter = due_filter | (
        (OutreachEnrollment.state == "ACTIVE")
        & OutreachEnrollment.next_send_at.is_not(None)
        & (OutreachEnrollment.next_send_at <= now)
    )
    followups_stmt = (
        select(OutreachEnrollment, JobCandidate, CandidateProfile, JobDescription)
        .join(JobCandidate, JobCandidate.id == OutreachEnrollment.job_candidate_id)
        .join(CandidateProfile, CandidateProfile.id == JobCandidate.candidate_id)
        .join(JobDescription, JobDescription.id == JobCandidate.job_id)
        .where(due_filter)
        .order_by(OutreachEnrollment.next_send_at.asc().nullsfirst())
    )
    followup_rows = (await db.execute(followups_stmt.limit(QUEUE_LIMIT))).all()
    followups = [
        {
            "job_id": jc.job_id,
            "job_title": job.title,
            "candidate_id": jc.candidate_id,
            "candidate_name": prof.full_name,
            "headline": prof.headline,
            "channel": enr.channel,
            "step_index": enr.step_index,
            "state": enr.state,
            "next_send_at": (
                enr.next_send_at.isoformat() if enr.next_send_at else None
            ),
            "reason": (
                "Send this LinkedIn follow-up by hand"
                if enr.state == "PAUSED"
                else "Follow-up is due"
            ),
        }
        for enr, jc, prof, job in followup_rows
    ]
    followups_total = await db.scalar(
        select(func.count()).select_from(OutreachEnrollment).where(due_filter)
    ) or 0

    # 3. New candidates from the latest runs — freshly sourced, not yet moved on.
    new_stmt = (
        select(JobCandidate, CandidateProfile, JobDescription)
        .join(CandidateProfile, CandidateProfile.id == JobCandidate.candidate_id)
        .join(JobDescription, JobDescription.id == JobCandidate.job_id)
        .where(JobCandidate.stage == "SOURCED")
        .order_by(JobCandidate.created_at.desc())
    )
    new_rows = (await db.execute(new_stmt.limit(QUEUE_LIMIT))).all()
    new_candidates = [
        {
            "job_id": jc.job_id,
            "job_title": job.title,
            "candidate_id": jc.candidate_id,
            "candidate_name": prof.full_name,
            "headline": prof.headline,
            "fit_score": prof.fit_score,
            "created_at": jc.created_at.isoformat() if jc.created_at else None,
        }
        for jc, prof, job in new_rows
    ]
    new_total = await db.scalar(
        select(func.count())
        .select_from(JobCandidate)
        .where(JobCandidate.stage == "SOURCED")
    ) or 0

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "counts": {
            "replies": int(replies_total),
            "followups": int(followups_total),
            "new_candidates": int(new_total),
        },
        "replies": replies,
        "followups": followups,
        "new_candidates": new_candidates,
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