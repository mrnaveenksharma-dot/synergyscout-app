"""add outreach_enrollments — the follow-up cadence state machine (3.4)

Revision ID: 0014
Revises: 0013
Create Date: 2026-08-14 00:00:00

0013 recorded every message that went out. This table decides what goes out
*next*: one row per job_candidate link holding where the candidate is in the
follow-up sequence (``step_index``), when the next step is due (``next_send_at``),
on which channel, and whether/why the sequence has stopped.

``next_send_at`` is indexed so a Celery Beat tick can claim exactly the due rows
with ``SELECT ... FOR UPDATE SKIP LOCKED``. ``job_candidate_id`` is unique — a
person can only be in one live cadence per job, which is how "never let two jobs
chase the same person" is kept true (the enroller supersedes across jobs).
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "outreach_enrollments",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column(
            "job_candidate_id",
            sa.String(),
            sa.ForeignKey("job_candidates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("state", sa.String(length=16), server_default="ACTIVE", nullable=False),
        sa.Column("step_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("next_send_at", sa.DateTime(), nullable=True),
        sa.Column("channel", sa.String(length=20), server_default="LINKEDIN", nullable=False),
        sa.Column("stop_reason", sa.String(length=20), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("owner_id", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_outreach_enrollments_job_candidate_id",
        "outreach_enrollments",
        ["job_candidate_id"],
        unique=True,
    )
    op.create_index(
        "ix_outreach_enrollments_next_send_at",
        "outreach_enrollments",
        ["next_send_at"],
    )
    op.create_index(
        "ix_outreach_enrollments_owner_id", "outreach_enrollments", ["owner_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_outreach_enrollments_owner_id", table_name="outreach_enrollments")
    op.drop_index(
        "ix_outreach_enrollments_next_send_at", table_name="outreach_enrollments"
    )
    op.drop_index(
        "ix_outreach_enrollments_job_candidate_id", table_name="outreach_enrollments"
    )
    op.drop_table("outreach_enrollments")
