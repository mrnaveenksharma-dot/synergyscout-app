"""add app_settings runtime-override table

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-11 00:00:00

This migration also adopts the legacy Synergy Scout settings table, whose
columns were named setting_key / setting_value. Existing values are retained.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("app_settings"):
        columns = {column["name"] for column in inspector.get_columns("app_settings")}
        if "setting_key" in columns and "key" not in columns:
            op.alter_column("app_settings", "setting_key", new_column_name="key")
        if "setting_value" in columns and "value" not in columns:
            op.alter_column("app_settings", "setting_value", new_column_name="value")
        return

    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("app_settings")
