"""Semantic search over the Talent Lake via pgvector."""

import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models import CandidateProfile
from app.schemas.candidate import CandidateList
from app.schemas.common import SemanticSearchQuery
from app.services.scorer import build_embedding

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/search", tags=["search"])


@router.post("/semantic", response_model=CandidateList)
async def semantic_search(
    payload: SemanticSearchQuery,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Rank candidates by embedding similarity to the query text."""
    query_embedding = await build_embedding(payload.query)

    stmt = (
        select(CandidateProfile)
        .order_by(CandidateProfile.embedding.cosine_distance(query_embedding))
        .limit(payload.limit)
    )
    rows = await db.execute(stmt)
    items = [c for c in rows.scalars().all() if c.fit_score >= payload.min_fit_score]
    return {"items": items, "total": len(items)}
