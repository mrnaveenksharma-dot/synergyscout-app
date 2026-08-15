"""add job_descriptions.heartbeat_at for stuck-run detection

Revision ID: 0008
Revises: 0007
Create Date: 2026-08-14 00:00:00

A job whose pipeline process died mid-run stays in ``SOURCING`` forever, and
``POST /sourcing/jobs/{id}/run`` refuses to restart it with a 409 — the run is
unrecoverable through the UI, which is the worst possible outcome for the one
button the whole product hangs off.

There is no way to distinguish "still working" from "died twenty minutes ago"
from the status column alone, so the pipeline now stamps ``heartbeat_at`` as it
goes and the trigger endpoint treats a stale heartbeat as a dead run.

Existing rows are backfilled rather than left NULL. A row already sitting in
PARSING/SOURCING when this migration runs was almost certainly orphaned by the
restart that deployed it, so it is stamped with a NULL heartbeat and the reaper
treats NULL-on-a-running-job as stale — see app/services/job_state.py. Rows in
any other state never need one.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "job_descriptions",
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
    )
    # Partial index: the reaper only ever scans jobs that claim to be running,
    # which is a handful of rows out of the whole table.
    op.create_index(
        "ix_job_descriptions_running_heartbeat",
        "job_descriptions",
        ["heartbeat_at"],
        postgresql_where=sa.text("status IN ('QUEUED', 'PARSING', 'SOURCING')"),
    )


def downgrade() -> None:
    op.drop_index("ix_job_descriptions_running_heartbeat", table_name="job_descriptions")
    op.drop_column("job_descriptions", "heartbeat_at")
