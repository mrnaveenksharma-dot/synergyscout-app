"""Add a recruiter-controlled target to each sourcing job.

Revision ID: 0017
Revises: 0016
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "job_descriptions",
        sa.Column("target_candidates", sa.Integer(), server_default="20", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("job_descriptions", "target_candidates")
