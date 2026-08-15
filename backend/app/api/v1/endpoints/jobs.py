"""Job description endpoints: create, list, status, and candidate listing."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_db
from app.models import (
    CandidateProfile,
    JobCandidate,
    JobDescription,
    OutreachEnrollment,
    OutreachEvent,
)
from app.models.job_candidate import (
    OUTREACH_CHANNELS,
    OUTREACH_STATUSES,
    PIPELINE_STAGES,
)
from app.schemas.candidate import JobCandidateRead
from app.schemas.job import (
    JobCandidateStagePatch,
    JobCreate,
    JobDetail,
    JobFunnel,
    JobList,
    JobRead,
    OutreachEnrollmentRead,
    OutreachEventRead,
    OutreachReplyRequest,
    OutreachReplyResult,
    OutreachSendRequest,
)
from app.services import cadence, cadence_draft, outreach
from app.utils.llm import chat_json

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=JobRead, status_code=201)
async def create_job(payload: JobCreate, db: AsyncSession = Depends(get_db)) -> JobDescription:
    """Create a JD record. Pipeline is triggered separately via /run."""
    job = JobDescription(
        title=payload.title,
        raw_text=payload.raw_text,
        location_constraints=payload.location_constraints,
        status="DRAFT",
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job


@router.get("", response_model=JobList)
async def list_jobs(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> dict:
    total = await db.scalar(select(func.count()).select_from(JobDescription))
    result = await db.execute(
        select(JobDescription).order_by(JobDescription.created_at.desc()).limit(limit).offset(offset)
    )
    items = result.scalars().all()
    return {"items": items, "total": total or 0}


@router.get("/{job_id}", response_model=JobDetail)
async def get_job(job_id: str, db: AsyncSession = Depends(get_db)) -> JobDescription:
    job = await db.get(JobDescription, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.delete("/{job_id}")
async def delete_job(job_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    """Delete a job, its candidate links, and any candidates orphaned by it."""
    job = await db.get(JobDescription, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    link_result = await db.execute(
        select(JobCandidate.candidate_id).where(JobCandidate.job_id == job_id)
    )
    linked_candidate_ids = set(link_result.scalars().all())

    await db.execute(delete(JobCandidate).where(JobCandidate.job_id == job_id))
    await db.delete(job)
    await db.flush()

    if linked_candidate_ids:
        still_linked = set(
            (
                await db.execute(
                    select(JobCandidate.candidate_id).where(
                        JobCandidate.candidate_id.in_(linked_candidate_ids)
                    )
                )
            ).scalars().all()
        )
        orphaned_ids = linked_candidate_ids - still_linked
        if orphaned_ids:
            await db.execute(
                delete(CandidateProfile).where(
                    CandidateProfile.id.in_(orphaned_ids)
                )
            )

    await db.commit()
    return {"deleted": job_id, "candidates_removed": len(linked_candidate_ids)}


def _candidate_link_dict(profile: CandidateProfile, link: JobCandidate) -> dict:
    has_email = False
    has_verified_email = False
    has_phone = False
    for contact in profile.contacts:
        if contact.email:
            has_email = True
            if contact.is_verified:
                has_verified_email = True
        if contact.phone:
            has_phone = True
    return {
        "id": profile.id,
        "full_name": profile.full_name,
        "headline": profile.headline,
        "current_company": profile.current_company,
        "location": profile.location,
        "linkedin_url": profile.linkedin_url,
        "github_url": profile.github_url,
        "portfolio_url": profile.portfolio_url,
        "ai_summary": profile.ai_summary,
        "fit_score": link.fit_score if link.fit_score is not None else profile.fit_score,
        "fit_rationale": profile.fit_rationale,
        "raw_data": profile.raw_data,
        "created_at": profile.created_at,
        "stage": link.stage,
        "outreach_status": link.outreach_status,
        "outreach_channel": link.outreach_channel,
        "outreach_message": link.outreach_message,
        "shortlist_note": link.shortlist_note,
        "source_channel": link.source_channel,
        "has_email": has_email,
        "has_verified_email": has_verified_email,
        "has_phone": has_phone,
    }


@router.get("/{job_id}/candidates", response_model=list[JobCandidateRead])
async def get_job_candidates(job_id: str, db: AsyncSession = Depends(get_db)) -> list[dict]:
    job = await db.get(JobDescription, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    result = await db.execute(
        select(CandidateProfile, JobCandidate)
        .join(JobCandidate, JobCandidate.candidate_id == CandidateProfile.id)
        .where(JobCandidate.job_id == job_id)
        .options(selectinload(CandidateProfile.contacts))
    )
    rows = result.all()
    items = [_candidate_link_dict(profile, link) for profile, link in rows]
    items.sort(
        key=lambda c: (
            c["fit_score"] is not None and 0 or 1,
            -c["fit_score"] if c["fit_score"] is not None else 0,
        )
    )
    return items


@router.patch("/{job_id}/candidates/{candidate_id}", response_model=JobCandidateRead)
async def patch_job_candidate(
    job_id: str,
    candidate_id: str,
    payload: JobCandidateStagePatch,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Update a candidate's pipeline stage / outreach state within a job."""
    link = (
        await db.execute(
            select(JobCandidate)
            .options(selectinload(JobCandidate.candidate).selectinload(CandidateProfile.contacts))
            .where(JobCandidate.job_id == job_id, JobCandidate.candidate_id == candidate_id)
        )
    ).scalars().first()
    if link is None:
        raise HTTPException(status_code=404, detail="Candidate not linked to this job")

    if payload.stage is not None:
        if payload.stage not in PIPELINE_STAGES:
            raise HTTPException(status_code=400, detail=f"Invalid stage: {payload.stage}")
        link.stage = payload.stage
    if payload.outreach_status is not None:
        if payload.outreach_status not in OUTREACH_STATUSES:
            raise HTTPException(status_code=400, detail=f"Invalid outreach status: {payload.outreach_status}")
        link.outreach_status = payload.outreach_status
        if payload.outreach_status == "NOT_CONTACTED":
            link.outreach_channel = None
    if payload.outreach_channel is not None:
        if payload.outreach_channel not in OUTREACH_CHANNELS:
            raise HTTPException(status_code=400, detail=f"Invalid channel: {payload.outreach_channel}")
        link.outreach_channel = payload.outreach_channel
    if payload.outreach_message is not None:
        link.outreach_message = payload.outreach_message
    if payload.shortlist_note is not None:
        link.shortlist_note = payload.shortlist_note

    await db.commit()
    await db.refresh(link)
    await db.refresh(link.candidate)
    return _candidate_link_dict(link.candidate, link)


@router.get("/{job_id}/funnel", response_model=JobFunnel)
async def get_job_funnel(job_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    """Per-stage counts for a job's pipeline (drives the stage-gate UI)."""
    job = await db.get(JobDescription, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    row = (
        await db.execute(
            select(
                JobCandidate.stage,
                func.count(),
            )
            .where(JobCandidate.job_id == job_id)
            .group_by(JobCandidate.stage)
        )
    ).all()
    stages = {stage: 0 for stage in PIPELINE_STAGES}
    for stage, count in row:
        if stage in stages:
            stages[stage] = count
    row_out = (
        await db.execute(
            select(
                JobCandidate.outreach_status,
                func.count(),
            )
            .where(JobCandidate.job_id == job_id)
            .group_by(JobCandidate.outreach_status)
        )
    ).all()
    outreach = {status: 0 for status in OUTREACH_STATUSES}
    for status, count in row_out:
        if status in outreach:
            outreach[status] = count
    return {
        "job_id": job_id,
        "job_title": job.title,
        "total": sum(stages.values()),
        "stages": stages,
        "outreach": outreach,
    }


@router.post("/{job_id}/candidates/{candidate_id}/outreach-draft")
async def draft_outreach(
    job_id: str,
    candidate_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Draft a personalized LinkedIn opening message for a candidate.

    Uses the configured LLM. Degrades to a deterministic template when no
    LLM endpoint is configured or the call fails.
    """
    link = (
        await db.execute(
            select(JobCandidate)
            .options(selectinload(JobCandidate.candidate))
            .where(JobCandidate.job_id == job_id, JobCandidate.candidate_id == candidate_id)
        )
    ).scalars().first()
    if link is None:
        raise HTTPException(status_code=404, detail="Candidate not linked to this job")
    profile = link.candidate
    job = await db.get(JobDescription, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    draft = await _llm_outreach_draft(job, profile)
    return {"candidate_id": candidate_id, "message": draft}


@router.post("/{job_id}/candidates/{candidate_id}/send")
async def send_candidate_outreach(
    job_id: str,
    candidate_id: str,
    payload: OutreachSendRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Send an email (automatic) or record a manual LinkedIn/WhatsApp send.

    Email goes out through Resend and is tracked; LinkedIn and WhatsApp can't be
    sent by any tool, so this records the user's "I sent it" confirmation, which
    is what the follow-up cadence schedules from. Advances the candidate's
    outreach status to CONTACTED.
    """
    try:
        event = await outreach.send_outreach(
            db,
            job_id=job_id,
            candidate_id=candidate_id,
            channel=payload.channel,
            subject=payload.subject,
            body=payload.body,
        )
    except outreach.OutreachError as exc:
        await db.rollback()
        raise HTTPException(status_code=exc.status, detail=exc.message) from exc
    await db.commit()
    await db.refresh(event)
    return OutreachEventRead.model_validate(event).model_dump()


@router.get(
    "/{job_id}/candidates/{candidate_id}/outreach",
    response_model=list[OutreachEventRead],
)
async def get_candidate_outreach(
    job_id: str,
    candidate_id: str,
    db: AsyncSession = Depends(get_db),
) -> list[OutreachEvent]:
    """The outreach timeline for one candidate within a job, newest first."""
    link = (
        await db.execute(
            select(JobCandidate.id).where(
                JobCandidate.job_id == job_id,
                JobCandidate.candidate_id == candidate_id,
            )
        )
    ).scalars().first()
    if link is None:
        raise HTTPException(status_code=404, detail="Candidate not linked to this job")
    rows = (
        await db.execute(
            select(OutreachEvent)
            .where(OutreachEvent.job_candidate_id == link)
            .order_by(OutreachEvent.created_at.desc())
        )
    ).scalars().all()
    return list(rows)


@router.post(
    "/{job_id}/candidates/{candidate_id}/reply",
    response_model=OutreachReplyResult,
)
async def capture_candidate_reply(
    job_id: str,
    candidate_id: str,
    payload: OutreachReplyRequest,
    db: AsyncSession = Depends(get_db),
) -> OutreachReplyResult:
    """Paste-the-reply box (3.3): read a candidate's reply and act on it.

    The AI classifies interest, extracts notice period / salary / email / phone,
    and drafts a response. The reply is recorded as an INBOUND event, the
    candidate's funnel status is updated, and the follow-up cadence is stopped
    (permanently on a clear no).
    """
    link = (
        await db.execute(
            select(JobCandidate)
            .options(selectinload(JobCandidate.candidate))
            .where(JobCandidate.job_id == job_id, JobCandidate.candidate_id == candidate_id)
        )
    ).scalars().first()
    if link is None:
        raise HTTPException(status_code=404, detail="Candidate not linked to this job")

    job = await db.get(JobDescription, job_id)
    analysis = await cadence_draft.analyze_reply(
        payload.text, job=job, profile=link.candidate
    )

    event = OutreachEvent(
        job_candidate_id=link.id,
        channel=payload.channel.upper(),
        direction="INBOUND",
        status="DELIVERED",
        body=payload.text,
        provider="MANUAL",
        sent_at=outreach._now(),
        owner_id=link.owner_id,
    )
    db.add(event)

    # A reply moves the funnel forward; only advance, never regress a later state.
    link.outreach_status = analysis["status"]
    await cadence.record_reply(db, link, declined=analysis["declined"])

    await db.flush()
    await db.commit()
    await db.refresh(event)
    return OutreachReplyResult(event=OutreachEventRead.model_validate(event), **analysis)


@router.get(
    "/{job_id}/candidates/{candidate_id}/enrollment",
    response_model=OutreachEnrollmentRead | None,
)
async def get_candidate_enrollment(
    job_id: str,
    candidate_id: str,
    db: AsyncSession = Depends(get_db),
) -> OutreachEnrollment | None:
    """The candidate's follow-up cadence state for this job, or null if none."""
    link_id = (
        await db.execute(
            select(JobCandidate.id).where(
                JobCandidate.job_id == job_id,
                JobCandidate.candidate_id == candidate_id,
            )
        )
    ).scalars().first()
    if link_id is None:
        raise HTTPException(status_code=404, detail="Candidate not linked to this job")
    return (
        await db.execute(
            select(OutreachEnrollment).where(
                OutreachEnrollment.job_candidate_id == link_id
            )
        )
    ).scalars().first()


def _fallback_outreach(job: JobDescription, profile: CandidateProfile) -> str:
    company = f" at {profile.current_company}" if profile.current_company else ""
    return (
        f"Hi {profile.full_name.split()[0]}, I came across your profile{company} while "
        f"looking for {job.title} candidates. Your background in "
        f"{profile.headline or 'software engineering'} looks like a strong fit. "
        f"Would you be open to a quick chat about the role? Happy to share more details."
    )


async def _llm_outreach_draft(job: JobDescription, profile: CandidateProfile) -> str:
    """Ask the LLM for a short, personal LinkedIn cold message. Template fallback."""
    system = (
        "You write concise, warm LinkedIn cold outreach messages for recruiters. "
        "Never mention being a bot or an AI. 2-4 short sentences, one clear ask "
        "(a quick chat). No hashtags, no emoji, no placeholders. Return JSON "
        'with a single "message" field.'
    )
    user = (
        f"Job: {job.title}\n"
        f"Location: {job.location_constraints or 'flexible'}\n"
        f"Required skills: {', '.join(job.parsed_skills or []) or 'not specified'}\n\n"
        f"Candidate name: {profile.full_name}\n"
        f"Current role: {profile.headline or 'n/a'}\n"
        f"Current company: {profile.current_company or 'n/a'}\n"
        f"Reason they might fit: {profile.fit_rationale or 'strong overall background'}\n\n"
        f"Write the outreach message."
    )
    result = await chat_json(system, user)
    if result and isinstance(result, dict) and result.get("message"):
        return str(result["message"]).strip()
    return _fallback_outreach(job, profile)
