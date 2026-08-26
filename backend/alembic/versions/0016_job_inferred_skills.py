"""add inferred_skills JSON column to job_descriptions

Revision ID: 0016
Revises: 0015
Create Date: 2026-08-14 00:00:00

The AI completes a thin JD by inferring closely-related skills. Those inferred
skills are stored SEPARATELY from ``parsed_skills`` (the skills actually stated
in the JD) so the UI can show them apart and the recruiter can remove any the
AI guessed wrong before the Boolean search runs.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "job_descriptions",
        sa.Column("inferred_skills", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("job_descriptions", "inferred_skills")
