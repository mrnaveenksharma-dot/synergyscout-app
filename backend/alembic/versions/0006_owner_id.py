"""add nullable owner_id for future multi-user, index app_settings updated_at

Revision ID: 0006
Revises: 0005
Create Date: 2026-08-14 00:00:00

Authentication is single-account today: one password, no user table. But every
row that will eventually need an owner gets a nullable ``owner_id`` now, while
the tables are small and the column costs nothing. Adding it later would mean a
backfill on live data plus a NOT NULL migration on tables under load.

Nullable and unconstrained on purpose — there is no ``users`` table to point a
foreign key at yet. When one exists, the follow-up is a single
``create_foreign_key`` per table, not a data migration.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWNED_TABLES = ("job_descriptions", "job_candidates", "candidate_profiles")


def upgrade() -> None:
    for table in _OWNED_TABLES:
        op.add_column(table, sa.Column("owner_id", sa.String(length=64), nullable=True))
        op.create_index(f"ix_{table}_owner_id", table, ["owner_id"])


def downgrade() -> None:
    for table in _OWNED_TABLES:
        op.drop_index(f"ix_{table}_owner_id", table_name=table)
        op.drop_column(table, "owner_id")
