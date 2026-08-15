"""Run bookkeeping for sourcing: a seen-URL ledger and per-run records.

These two tables are what make re-running a job safe and cheap (4.10a).

``SourcingSeenUrl`` — every candidate URL a run has already discovered for a
job. Checked before enrichment, so a repeat discovery costs one index lookup
instead of a paid Exa fetch, an LLM summary and an embedding. Without it, every
re-run re-issues the same X-Ray queries against the same index and pays full
price to rediscover the same people.

``SourcingRun`` — one row per run, capturing what it cost and produced
(queries issued, URLs seen, new candidates, whether it hit target). The sidebar
already has a "Sourcing runs" item; until now it derived fake "runs" from the
jobs list. This gives it something real, and gives a re-run a visible before/
after.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

# A run's lifecycle. RUNNING is stamped at the start; the pipeline rewrites it to
# one of the terminal states at the end. COMPLETE_UNDER_TARGET is distinct from
# COMPLETE so a thin run (found 3 when 20 were wanted) is visible as such rather
# than looking like a success.
RUN_STATUSES = ("RUNNING", "COMPLETE", "COMPLETE_UNDER_TARGET", "FAILED")

RUN_TRIGGERS = ("MANUAL", "SCHEDULED")


class SourcingSeenUrl(Base):
    """A candidate URL already discovered for a job, so re-runs skip it.

    Unique on ``(job_id, url)``: the same person can legitimately appear for two
    different jobs, but within one job a URL is seen once. ``first_seen_run_id``
    records which run first surfaced it, so a "new since you last looked" diff
    can be built later (Phase 4.10) without a schema change.
    """

    __tablename__ = "sourcing_seen_urls"
    __table_args__ = (UniqueConstraint("job_id", "url", name="uq_seen_job_url"),)

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str] = mapped_column(
        ForeignKey("job_descriptions.id", ondelete="CASCADE"), index=True
    )
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    first_seen_run_id: Mapped[str | None] = mapped_column(String(64))
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )


class SourcingRun(Base):
    """One sourcing run for a job, with what it cost and produced."""

    __tablename__ = "sourcing_runs"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str] = mapped_column(
        ForeignKey("job_descriptions.id", ondelete="CASCADE"), index=True
    )
    trigger: Mapped[str] = mapped_column(String(16), default="MANUAL")
    status: Mapped[str] = mapped_column(String(32), default="RUNNING")

    started_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)

    # What the run did. Counters, filled in as the run progresses and finalised
    # at the end. api_cost_estimate is a rough tally of paid external calls
    # (fetches + embeddings + summaries), not a currency figure — a relative
    # signal for "was this run expensive" rather than a bill.
    queries_issued: Mapped[int] = mapped_column(Integer, default=0)
    urls_seen: Mapped[int] = mapped_column(Integer, default=0)
    new_candidates: Mapped[int] = mapped_column(Integer, default=0)
    internal_pool_hits: Mapped[int] = mapped_column(Integer, default=0)
    api_cost_estimate: Mapped[float] = mapped_column(Float, default=0.0)

    # Reserved for multi-user; see migration 0006.
    owner_id: Mapped[str | None] = mapped_column(String(64), index=True)
