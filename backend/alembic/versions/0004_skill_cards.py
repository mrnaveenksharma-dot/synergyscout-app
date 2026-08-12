"""add skill_cards + candidate_cards (Talent Pool) tables

Revision ID: 0004
Revises: 0003
Create Date: 2026-08-11 00:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "skill_cards",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("keywords", JSONB(), nullable=True),
        sa.Column("color", sa.String(length=40), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "candidate_cards",
        sa.Column(
            "candidate_id",
            sa.String(),
            sa.ForeignKey("candidate_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "skill_card_id",
            sa.String(),
            sa.ForeignKey("skill_cards.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("candidate_id", "skill_card_id"),
    )


def downgrade() -> None:
    op.drop_table("candidate_cards")
    op.drop_table("skill_cards")
