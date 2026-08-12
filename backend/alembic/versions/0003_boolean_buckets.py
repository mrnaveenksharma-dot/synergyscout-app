"""add boolean_buckets JSON column to job_descriptions

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-11 00:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "job_descriptions",
        sa.Column("boolean_buckets", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("job_descriptions", "boolean_buckets")
