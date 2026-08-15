"""Talent Pool endpoints: skill cards, their candidates, and reclassification.

The Talent Pool is the durable, cross-job collection of every candidate that
has been sourced. Skill cards categorize the pool automatically — a profile
lands in any card whose keywords match its text, so the same person can appear
under "AI / Machine Learning" and "Backend Engineering" at once.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models import CandidateProfile, SkillCard, candidate_cards
from app.schemas.talent_pool import (
    ReclassifyResponse,
    SkillCardCandidateList,
    SkillCardCreate,
    SkillCardList,
    SkillCardRead,
    SkillCardUpdate,
)
from app.services import talent_pool

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/talent-pool", tags=["talent-pool"])


async def _card_with_count(
    session: AsyncSession, card: SkillCard
) -> SkillCardRead:
    count = await session.scalar(
        select(func.count())
        .select_from(candidate_cards)
        .where(candidate_cards.c.skill_card_id == card.id)
    )
    return SkillCardRead(
        id=card.id,
        name=card.name,
        description=card.description,
        keywords=card.keywords or [],
        color=card.color,
        created_at=card.created_at,
        candidate_count=count or 0,
    )


@router.get("/cards", response_model=SkillCardList)
async def list_cards(db: AsyncSession = Depends(get_db)) -> dict:
    """List every skill card with its candidate count."""
    cards = await talent_pool.ensure_default_cards(db)
    items = [await _card_with_count(db, card) for card in cards]
    # `ensure_default_cards` only flushes — it is called from inside the pipeline
    # too, where committing would end a transaction it does not own. The endpoint
    # owns this session, so seeding the defaults on first load is committed here.
    await db.commit()
    return {"items": items, "total": len(items)}


@router.post("/cards", response_model=SkillCardRead, status_code=201)
async def create_card(
    payload: SkillCardCreate, db: AsyncSession = Depends(get_db)
) -> SkillCard:
    """Create a custom skill card. Keywords drive future auto-classification."""
    card = SkillCard(
        name=payload.name,
        description=payload.description,
        keywords=payload.keywords or [],
        color=payload.color or "slate",
    )
    db.add(card)
    await db.commit()
    await db.refresh(card)
    return card


@router.patch("/cards/{card_id}", response_model=SkillCardRead)
async def update_card(
    card_id: str, payload: SkillCardUpdate, db: AsyncSession = Depends(get_db)
) -> SkillCard:
    card = await db.get(SkillCard, card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(card, key, value)
    await db.commit()
    await db.refresh(card)
    return card


@router.delete("/cards/{card_id}")
async def delete_card(card_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    card = await db.get(SkillCard, card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")
    await db.delete(card)
    await db.commit()
    return {"deleted": card_id}


@router.get("/cards/{card_id}/candidates", response_model=SkillCardCandidateList)
async def card_candidates(
    card_id: str, db: AsyncSession = Depends(get_db)
) -> dict:
    """List the profiles sitting in a given skill card."""
    card = await db.get(SkillCard, card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")
    rows = await db.execute(
        select(CandidateProfile)
        .join(candidate_cards, candidate_cards.c.candidate_id == CandidateProfile.id)
        .where(candidate_cards.c.skill_card_id == card_id)
        .order_by(CandidateProfile.fit_score.desc())
    )
    items = rows.scalars().all()
    return {
        "card_id": card.id,
        "card_name": card.name,
        "items": items,
        "total": len(items),
    }


@router.post("/reclassify", response_model=ReclassifyResponse)
async def reclassify(db: AsyncSession = Depends(get_db)) -> dict:
    """Re-run auto-classification over every profile in the pool.

    Use after editing card keywords or adding new default cards so existing
    profiles pick up the updated categorization.
    """
    processed = await talent_pool.reclassify_pool(db)
    await db.commit()
    return {"profiles_processed": processed}
