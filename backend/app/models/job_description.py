import uuid
from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import get_settings
from app.models.base import Base

settings = get_settings()


class JobDescription(Base):
    __tablename__ = "job_descriptions"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    parsed_skills: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    # Skills the AI INFERRED to complete a thin JD, kept apart from the stated
    # ``parsed_skills`` so the UI can label them "Added by Synergy Scout" and the
    # recruiter can remove any wrong guess before the Boolean search runs. Same
    # {category: [skills]} shape as ``parsed_skills``.
    inferred_skills: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    location_constraints: Mapped[str | None] = mapped_column(String(255))
    # Recruiter-selected number of qualified candidates to source for this job.
    target_candidates: Mapped[int] = mapped_column(Integer, nullable=False, default=20, server_default="20")
    generated_xray_queries: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    boolean_buckets: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)

    # Pipeline state (DRAFT -> PARSING -> SOURCING -> COMPLETE / FAILED)
    status: Mapped[str] = mapped_column(String(32), default="DRAFT")
    progress: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(Text)

    # Last time the running pipeline reported that it was still alive. A job in
    # PARSING/SOURCING whose heartbeat has gone quiet is not running any more —
    # the process was killed, the laptop slept, the container restarted — and
    # without this there is no way to tell that apart from a slow run, so
    # `POST /sourcing/jobs/{id}/run` refused it with a 409 forever. Timezone-aware
    # on purpose: this is compared against `now()` in a different process.
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # The embedding of this job's skill matrix, computed once when the pipeline
    # parses the JD and reused on every subsequent run instead of being rebuilt
    # from scratch each time. The skill matrix does not change between runs of the
    # same job, so re-embedding it every run was one identical paid embedding call
    # per run for no new information. ``skills_fingerprint`` records the text the
    # vector was built from, so a JD whose skills were edited (a re-parse) rebuilds
    # the embedding rather than scoring against a stale one.
    skills_embedding = mapped_column(Vector(settings.embedding_dim), nullable=True)
    skills_fingerprint: Mapped[str | None] = mapped_column(String(64))

    # Reserved for multi-user. Nullable and unconstrained until a users table
    # exists — see migration 0006 for why it is added now rather than later.
    owner_id: Mapped[str | None] = mapped_column(String(64), index=True)
