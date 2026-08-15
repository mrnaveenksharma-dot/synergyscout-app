"""add sourcing_seen_urls and sourcing_runs for safe, cheap re-runs

Revision ID: 0012
Revises: 0011
Create Date: 2026-08-14 00:00:00

Re-running a job used to re-issue identical X-Ray queries and pay full SERP +
Exa + LLM cost to rediscover the same people, because nothing recorded what a
prior run had already seen (Phase 4.10a).

``sourcing_seen_urls`` is that record: one row per (job, candidate URL). The
pipeline checks it before enrichment, so a repeat discovery costs one index
lookup instead of a paid fetch + summary + embedding. Unique on (job_id, url) —
the same person can appear for two different jobs, but within one job a URL is
seen once.

``sourcing_runs`` is one row per run with what it cost and produced, so the
"Sourcing runs" screen can show real runs (and a re-run's before/after) instead
of deriving fake rows from the jobs list.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sourcing_seen_urls",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column(
            "job_id",
            sa.String(),
            sa.ForeignKey("job_descriptions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("first_seen_run_id", sa.String(length=64), nullable=True),
        sa.Column(
            "discovered_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("job_id", "url", name="uq_seen_job_url"),
    )
    op.create_index(
        "ix_sourcing_seen_urls_job_id", "sourcing_seen_urls", ["job_id"]
    )

    op.create_table(
        "sourcing_runs",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column(
            "job_id",
            sa.String(),
            sa.ForeignKey("job_descriptions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("trigger", sa.String(length=16), server_default="MANUAL", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="RUNNING", nullable=False),
        sa.Column(
            "started_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("queries_issued", sa.Integer(), server_default="0", nullable=False),
        sa.Column("urls_seen", sa.Integer(), server_default="0", nullable=False),
        sa.Column("new_candidates", sa.Integer(), server_default="0", nullable=False),
        sa.Column("internal_pool_hits", sa.Integer(), server_default="0", nullable=False),
        sa.Column("api_cost_estimate", sa.Float(), server_default="0", nullable=False),
        sa.Column("owner_id", sa.String(length=64), nullable=True),
    )
    op.create_index("ix_sourcing_runs_job_id", "sourcing_runs", ["job_id"])
    op.create_index("ix_sourcing_runs_owner_id", "sourcing_runs", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_sourcing_runs_owner_id", table_name="sourcing_runs")
    op.drop_index("ix_sourcing_runs_job_id", table_name="sourcing_runs")
    op.drop_table("sourcing_runs")
    op.drop_index("ix_sourcing_seen_urls_job_id", table_name="sourcing_seen_urls")
    op.drop_table("sourcing_seen_urls")
