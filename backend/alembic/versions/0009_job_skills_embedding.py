"""add job_descriptions.skills_embedding + skills_fingerprint

Revision ID: 0009
Revises: 0008
Create Date: 2026-08-14 00:00:00

The pipeline embeds the job's skill matrix at the start of every run so fit
scores can blend semantic similarity against the role. That matrix does not
change between runs of the same job, yet the embedding was rebuilt from scratch
each time — one identical paid embedding call per run, producing the same vector
it produced last time.

This stores the vector on the job row. ``skills_embedding`` holds it;
``skills_fingerprint`` records a hash of the exact text it was built from, so a
job whose skills were edited (a JD re-parse changes the matrix) recomputes the
embedding rather than scoring candidates against a stale one. A run reuses the
stored vector only when the fingerprint still matches.

Both columns are nullable and backfilled to NULL: existing jobs simply compute
and store their embedding on their next run, exactly as if run for the first
time. Nothing needs a data migration.

The vector dimension mirrors ``candidate_profiles.embedding`` (0001) so the two
are always comparable — the same ``settings.embedding_dim`` drives both.
"""
from collections.abc import Sequence

import pgvector.sqlalchemy
import sqlalchemy as sa

from alembic import op
from app.core.config import get_settings

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_DIM = get_settings().embedding_dim


def upgrade() -> None:
    op.add_column(
        "job_descriptions",
        sa.Column("skills_embedding", pgvector.sqlalchemy.Vector(_DIM), nullable=True),
    )
    op.add_column(
        "job_descriptions",
        sa.Column("skills_fingerprint", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("job_descriptions", "skills_fingerprint")
    op.drop_column("job_descriptions", "skills_embedding")
