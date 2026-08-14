import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class JobDescription(Base):
    __tablename__ = "job_descriptions"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    parsed_skills: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    location_constraints: Mapped[str | None] = mapped_column(String(255))
    generated_xray_queries: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    boolean_buckets: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)

    # Pipeline state (DRAFT -> PARSING -> SOURCING -> COMPLETE / FAILED)
    status: Mapped[str] = mapped_column(String(32), default="DRAFT")
    progress: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Reserved for multi-user. Nullable and unconstrained until a users table
    # exists — see migration 0006 for why it is added now rather than later.
    owner_id: Mapped[str | None] = mapped_column(String(64), index=True)
