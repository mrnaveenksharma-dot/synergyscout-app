"""add candidate_profiles.embedding_is_semantic

Revision ID: 0010
Revises: 0009
Create Date: 2026-08-14 00:00:00

Real embeddings (from the embedding API) and the deterministic MD5-hash fallback
vectors (written when no key is configured) both landed in
``candidate_profiles.embedding`` with no way to tell them apart. A vector search
then returned the hash vectors as neighbours — noise that reads as a match, and
which the internal-pool search (4.1) and hybrid search would both surface.

This adds a boolean flag so every vector query can exclude the fallback vectors.
Existing rows default to ``False`` (treated as non-semantic / not trustworthy for
similarity): the safe assumption, since the flag was not recorded when they were
written. A later run with a key configured overwrites the vector and sets the
flag true, so the pool heals itself as it is re-profiled.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "candidate_profiles",
        sa.Column(
            "embedding_is_semantic",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("candidate_profiles", "embedding_is_semantic")
