"""add HNSW index on candidate embeddings (semantic rows only)

Revision ID: 0011
Revises: 0010
Create Date: 2026-08-14 00:00:00

``POST /search/semantic`` orders by ``embedding <=> query`` but no index existed
on the column, so every search was an exact sequential scan computing a
1536-float cosine distance for every candidate row — fine at a few hundred rows,
linearly slower as the Talent Lake grows.

This adds an HNSW index (``vector_cosine_ops``, matching the ``cosine_distance``
the query uses). HNSW rather than IVFFlat because the corpus grows continuously
and never has a natural "retrain the centroids" moment — HNSW needs no training
step and degrades gracefully as rows are added.

The index is **partial**: ``WHERE embedding_is_semantic`` mirrors exactly the
filter the search query applies (0010 / D6). The MD5-hash fallback vectors are
never returned by search, so indexing them would only bloat the graph. Rows
whose embedding is the fallback simply aren't in the index; when a later run with
a real key backfills the vector and flips the flag, the row enters the index.

Build parameters ``m=16, ef_construction=64`` are the pgvector defaults — a sound
starting point for this size. ``hnsw.ef_search`` (the query-time
recall/speed knob) is left at its default here and can be tuned per session later
without a migration.
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_candidate_profiles_embedding_hnsw "
        "ON candidate_profiles "
        "USING hnsw (embedding vector_cosine_ops) "
        "WITH (m = 16, ef_construction = 64) "
        "WHERE embedding_is_semantic"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_candidate_profiles_embedding_hnsw")
