"""add candidate_profiles.ai_briefing

Revision ID: 0015
Revises: 0014
Create Date: 2026-08-15 00:00:00

The one-line ``ai_summary`` stays as-is (it feeds cards and dashboard rows),
but a recruiter needs more than a sentence to walk into a screening call. This
adds a JSONB ``ai_briefing`` holding a structured, JD-aware briefing: a short
overview, standout strengths, the required skills that still need verifying, and
suggested screening questions. JSONB (not text) so the profile drawer renders
sections without parsing prose.

Nullable, no server default: candidates profiled before this column existed —
and any profiled while no LLM is configured — simply have no briefing, and the
UI falls back to the one-line summary.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "candidate_profiles",
        sa.Column("ai_briefing", postgresql.JSONB(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("candidate_profiles", "ai_briefing")
