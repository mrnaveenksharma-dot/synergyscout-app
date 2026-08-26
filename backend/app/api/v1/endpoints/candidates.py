"""Candidate endpoints: list/search, detail drawer, shortlist actions."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_db
from app.models import CandidateProfile, ContactInfo, JobCandidate
from app.schemas.candidate import (
    CandidateDetail,
    CandidateList,
    CandidateRead,
    CandidateShortlistPatch,
    ContactInfoRead,
)

router = APIRouter(prefix="/candidates", tags=["candidates"])


@router.get("", response_model=CandidateList)
async def list_candidates(
    search: str | None = None,
    min_fit_score: float = Query(0.0, ge=0.0, le=100.0),
    has_contact: bool = False,
    has_verified_email: bool = False,
    sort: str = Query("fit", pattern="^(fit|priority)$"),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(CandidateProfile)
    conditions = []

    if search:
        like = f"%{search}%"
        conditions.append(
            or_(
                CandidateProfile.full_name.ilike(like),
                CandidateProfile.headline.ilike(like),
                CandidateProfile.ai_summary.ilike(like),
            )
        )
    if min_fit_score > 0:
        conditions.append(CandidateProfile.fit_score >= min_fit_score)
    if has_verified_email:
        conditions.append(
            ContactInfo.is_verified.is_(True) & ContactInfo.email.isnot(None)
        )

    # Any join to ContactInfo can multiply rows (a candidate can have several
    # contacts), so we select DISTINCT profiles and count DISTINCT profile ids.
    needs_contact_join = has_contact or has_verified_email
    if needs_contact_join:
        stmt = stmt.join(ContactInfo)
        count_stmt = (
            select(func.count(func.distinct(CandidateProfile.id)))
            .select_from(CandidateProfile)
            .join(ContactInfo)
        )
    else:
        count_stmt = select(func.count()).select_from(CandidateProfile)

    for cond in conditions:
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if needs_contact_join:
        stmt = stmt.distinct()

    total = await db.scalar(count_stmt) or 0
    # "priority" sorts on the receptiveness score stored inside the raw_data
    # JSONB (raw_data -> outreach_priority -> score). Candidates profiled before
    # scoring existed have no key there; nulls_last keeps them below scored ones
    # rather than floating to the top on some backends.
    if sort == "priority":
        priority_score = CandidateProfile.raw_data["outreach_priority"][
            "score"
        ].as_integer()
        order_by = priority_score.desc().nulls_last()
    else:
        order_by = CandidateProfile.fit_score.desc()
    result = await db.execute(
        stmt.order_by(order_by).limit(limit).offset(offset)
    )
    return {"items": result.scalars().all(), "total": total}


@router.get("/{candidate_id}", response_model=CandidateDetail)
async def get_candidate(candidate_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    result = await db.execute(
        select(CandidateProfile)
        .options(
            selectinload(CandidateProfile.contacts),
            selectinload(CandidateProfile.jobs).selectinload(JobCandidate.job),
        )
        .where(CandidateProfile.id == candidate_id)
    )
    profile = result.scalars().first()
    if profile is None:
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Which jobs this candidate is linked to, so the profile page can offer
    # "Reach out" scoped to a job. Newest link first. Built by hand because a
    # JobCandidate row has no ``job_title`` — that lives on the related job.
    links = sorted(profile.jobs, key=lambda link: link.created_at, reverse=True)
    payload = CandidateRead.model_validate(profile).model_dump()
    payload["contacts"] = [
        ContactInfoRead.model_validate(c).model_dump() for c in profile.contacts
    ]
    payload["raw_bio"] = profile.raw_bio
    payload["jobs"] = [
        {
            "job_id": link.job_id,
            "job_title": link.job.title if link.job else "Untitled job",
            "stage": link.stage,
            "outreach_status": link.outreach_status,
            "outreach_channel": link.outreach_channel,
            "outreach_message": link.outreach_message,
        }
        for link in links
    ]
    return payload


@router.patch("/{candidate_id}", response_model=CandidateDetail)
async def shortlist_candidate(
    candidate_id: str,
    payload: CandidateShortlistPatch,
    db: AsyncSession = Depends(get_db),
) -> CandidateProfile:
    """Shortlist or annotate a candidate across all linked jobs."""
    profile = await db.get(CandidateProfile, candidate_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Candidate not found")

    if payload.status:
        result = await db.execute(
            select(JobCandidate).where(JobCandidate.candidate_id == candidate_id)
        )
        for link in result.scalars().all():
            link.status = payload.status
    if payload.fit_score is not None:
        profile.fit_score = payload.fit_score
    if payload.shortlist_note is not None:
        # store note on the most recent job link
        result = await db.execute(
            select(JobCandidate)
            .where(JobCandidate.candidate_id == candidate_id)
            .order_by(JobCandidate.created_at.desc())
            .limit(1)
        )
        link = result.scalars().first()
        if link:
            link.shortlist_note = payload.shortlist_note

    await db.commit()
    await db.refresh(profile)
    return await get_candidate(candidate_id, db)
