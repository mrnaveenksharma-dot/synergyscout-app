"""Semantic search over the Talent Lake via pgvector."""

import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models import CandidateProfile
from app.schemas.candidate import CandidateList
from app.schemas.common import SemanticSearchQuery
from app.services.scorer import build_embedding_with_flag

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/search", tags=["search"])


@router.post("/semantic", response_model=CandidateList)
async def semantic_search(
    payload: SemanticSearchQuery,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Rank candidates by embedding similarity to the query text.

    Only rows whose stored vector is a real embedding are ranked (D6): the
    MD5-hash fallback vectors written when no key was configured are noise in
    cosine space and would surface as false neighbours. If the query itself could
    only be embedded with the fallback (no key set now), similarity is
    meaningless, so we return an empty result rather than a random ordering.
    """
    query_embedding, query_semantic = await build_embedding_with_flag(payload.query)
    if not query_semantic:
        return {"items": [], "total": 0}

    # The fit-score floor must be applied *before* the limit, in SQL. The old
    # code limited to N rows and then dropped the ones below the floor in Python,
    # so "give me 25 candidates scoring 80+" could return 3 — the other 22 slots
    # were spent on high-similarity rows that failed the floor and were discarded.
    # Filtering in WHERE means the limit counts only rows that already qualify.
    stmt = (
        select(CandidateProfile)
        .where(CandidateProfile.embedding_is_semantic.is_(True))
        .where(CandidateProfile.fit_score >= payload.min_fit_score)
        .order_by(CandidateProfile.embedding.cosine_distance(query_embedding))
        .limit(payload.limit)
    )
    rows = await db.execute(stmt)
    items = list(rows.scalars().all())
    return {"items": items, "total": len(items)}
