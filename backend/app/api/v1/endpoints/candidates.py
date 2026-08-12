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
    CandidateShortlistPatch,
)

router = APIRouter(prefix="/candidates", tags=["candidates"])


@router.get("", response_model=CandidateList)
async def list_candidates(
    search: str | None = None,
    min_fit_score: float = Query(0.0, ge=0.0, le=100.0),
    has_contact: bool = False,
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(CandidateProfile)
    count_stmt = select(func.count()).select_from(CandidateProfile)

    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            or_(
                CandidateProfile.full_name.ilike(like),
                CandidateProfile.headline.ilike(like),
                CandidateProfile.ai_summary.ilike(like),
            )
        )
        count_stmt = count_stmt.where(
            or_(
                CandidateProfile.full_name.ilike(like),
                CandidateProfile.headline.ilike(like),
                CandidateProfile.ai_summary.ilike(like),
            )
        )
    if min_fit_score > 0:
        stmt = stmt.where(CandidateProfile.fit_score >= min_fit_score)
        count_stmt = count_stmt.where(CandidateProfile.fit_score >= min_fit_score)
    if has_contact:
        stmt = stmt.join(ContactInfo).distinct()
        count_stmt = count_stmt.join(ContactInfo).distinct()

    total = await db.scalar(count_stmt) or 0
    result = await db.execute(
        stmt.order_by(CandidateProfile.fit_score.desc()).limit(limit).offset(offset)
    )
    return {"items": result.scalars().all(), "total": total}


@router.get("/{candidate_id}", response_model=CandidateDetail)
async def get_candidate(candidate_id: str, db: AsyncSession = Depends(get_db)) -> CandidateProfile:
    result = await db.execute(
        select(CandidateProfile)
        .options(selectinload(CandidateProfile.contacts))
        .where(CandidateProfile.id == candidate_id)
    )
    profile = result.scalars().first()
    if profile is None:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return profile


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
