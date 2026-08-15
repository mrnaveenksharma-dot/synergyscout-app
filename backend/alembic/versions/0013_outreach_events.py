"""add outreach_events — one row per message sent to a candidate

Revision ID: 0013
Revises: 0012
Create Date: 2026-08-14 00:00:00

Before this the pipeline could *draft* a message (stored on job_candidates) but
nothing recorded that a message was ever sent, on what channel, when, or with
what result. Phase 3.1/3.2 needs that record: it is what a follow-up cadence
schedules from and what a conversation timeline is built out of.

One table, one row per outbound (later inbound) message, keyed to the
job_candidate link so the same person's outreach is tracked per job.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "outreach_events",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column(
            "job_candidate_id",
            sa.String(),
            sa.ForeignKey("job_candidates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("direction", sa.String(length=10), server_default="OUTBOUND", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="SENT", nullable=False),
        sa.Column("subject", sa.String(length=500), nullable=True),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("to_address", sa.String(length=320), nullable=True),
        sa.Column("provider", sa.String(length=20), nullable=True),
        sa.Column("provider_message_id", sa.String(length=200), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("owner_id", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_outreach_events_job_candidate_id",
        "outreach_events",
        ["job_candidate_id"],
    )
    op.create_index("ix_outreach_events_owner_id", "outreach_events", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_outreach_events_owner_id", table_name="outreach_events")
    op.drop_index("ix_outreach_events_job_candidate_id", table_name="outreach_events")
    op.drop_table("outreach_events")
