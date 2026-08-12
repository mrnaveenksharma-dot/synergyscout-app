"""add per-job pipeline stage + outreach fields to job_candidates

Revision ID: 0005
Revises: 0004
Create Date: 2026-08-12 00:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("job_candidates", sa.Column("stage", sa.String(length=32), nullable=True))
    op.add_column(
        "job_candidates", sa.Column("outreach_status", sa.String(length=32), nullable=True)
    )
    op.add_column(
        "job_candidates", sa.Column("outreach_channel", sa.String(length=20), nullable=True)
    )
    op.add_column("job_candidates", sa.Column("outreach_message", sa.Text(), nullable=True))
    # Existing links start at the first pipeline stage.
    op.execute("UPDATE job_candidates SET stage = 'SOURCED' WHERE stage IS NULL")
    op.execute("UPDATE job_candidates SET outreach_status = 'NOT_CONTACTED' WHERE outreach_status IS NULL")
    op.alter_column("job_candidates", "stage", nullable=False)
    op.alter_column("job_candidates", "outreach_status", nullable=False)


def downgrade() -> None:
    op.drop_column("job_candidates", "outreach_message")
    op.drop_column("job_candidates", "outreach_channel")
    op.drop_column("job_candidates", "outreach_status")
    op.drop_column("job_candidates", "stage")
