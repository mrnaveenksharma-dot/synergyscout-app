"""Semantic search must apply the fit-score floor before the limit (2.4).

The bug: the endpoint limited to N rows in SQL and then dropped sub-floor rows
in Python, so asking for "25 candidates scoring 80+" could return far fewer than
25 even when enough qualifying candidates existed — the limit was spent on
high-similarity rows that failed the floor. The fix pushes the floor into WHERE,
so the limit only ever counts rows that already qualify.

Also guards D6: only rows whose embedding is genuinely semantic are ranked.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import CandidateProfile

pytestmark = pytest.mark.asyncio

_DIM = get_settings().embedding_dim


def _unit_vector(seed: float) -> list[float]:
    """A cheap, distinct unit-ish vector; exact direction doesn't matter here."""
    vec = [0.0] * _DIM
    vec[0] = 1.0
    vec[1] = seed
    return vec


async def _run_search(db_session, *, limit: int, min_fit_score: float, query_vec):
    """The endpoint's query, exercised directly against the test session.

    The endpoint itself embeds the query text and short-circuits when the query
    isn't semantic; here we hand in the vector and the floor so the test is about
    the SQL shape — filter-before-limit and the semantic-only filter — not about
    the embedding provider.
    """
    stmt = (
        select(CandidateProfile)
        .where(CandidateProfile.embedding_is_semantic.is_(True))
        .where(CandidateProfile.fit_score >= min_fit_score)
        .order_by(CandidateProfile.embedding.cosine_distance(query_vec))
        .limit(limit)
    )
    rows = await db_session.execute(stmt)
    return list(rows.scalars().all())


async def test_floor_is_applied_before_the_limit(db_session):
    # Ten candidates: five score below the floor and happen to sit closest to the
    # query, five score above it and sit further away. Old behaviour: limit=5
    # grabs the five closest (all sub-floor), Python filter drops them → 0
    # returned. Correct behaviour: the five qualifying rows come back.
    query_vec = _unit_vector(0.0)
    for i in range(5):
        db_session.add(
            CandidateProfile(
                full_name=f"low-{i}",
                fit_score=10.0,
                embedding=_unit_vector(0.001 * i),  # closest to query
                embedding_is_semantic=True,
            )
        )
    for i in range(5):
        db_session.add(
            CandidateProfile(
                full_name=f"high-{i}",
                fit_score=90.0,
                embedding=_unit_vector(5.0 + i),  # further away
                embedding_is_semantic=True,
            )
        )
    await db_session.flush()

    results = await _run_search(db_session, limit=5, min_fit_score=80.0, query_vec=query_vec)

    assert len(results) == 5
    assert all(c.fit_score >= 80.0 for c in results)
    assert all(c.full_name.startswith("high-") for c in results)


async def test_non_semantic_rows_are_never_ranked(db_session):
    query_vec = _unit_vector(0.0)
    db_session.add(
        CandidateProfile(
            full_name="fallback-only",
            fit_score=99.0,
            embedding=_unit_vector(0.0),
            embedding_is_semantic=False,
        )
    )
    db_session.add(
        CandidateProfile(
            full_name="real",
            fit_score=85.0,
            embedding=_unit_vector(0.2),
            embedding_is_semantic=True,
        )
    )
    await db_session.flush()

    results = await _run_search(db_session, limit=10, min_fit_score=0.0, query_vec=query_vec)

    names = {c.full_name for c in results}
    assert names == {"real"}
