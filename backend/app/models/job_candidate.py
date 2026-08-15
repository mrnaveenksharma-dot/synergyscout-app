import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    # Imported for the relationship annotations below only. SQLAlchemy resolves
    # those names at runtime from its own registry, so a real import here would
    # be a circular one.
    from app.models.candidate_profile import CandidateProfile
    from app.models.job_description import JobDescription

# User-facing hiring funnel for a candidate within a job.
PIPELINE_STAGES = (
    "SOURCED",
    "SCREENING",
    "OUTREACH",
    "INTERVIEW",
    "OFFER",
    "HIRED",
)

OUTREACH_STATUSES = (
    "NOT_CONTACTED",
    "CONTACTED",
    "RESPONDED",
    "INTERESTED",
    "REJECTED",
)

OUTREACH_CHANNELS = ("LINKEDIN", "EMAIL")


class JobCandidate(Base):
    """Many-to-many link between a job description and a discovered candidate.

    Also tracks the candidate's stage in the pipeline for that job and the
    outreach workflow (LinkedIn/email) for that candidate within the job.
    """

    __tablename__ = "job_candidates"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str] = mapped_column(
        ForeignKey("job_descriptions.id", ondelete="CASCADE")
    )
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidate_profiles.id", ondelete="CASCADE")
    )

    source_channel: Mapped[str] = mapped_column(
        String(50), default="UNKNOWN"
    )  # XRAY | GITHUB | OPEN_WEB
    status: Mapped[str] = mapped_column(
        String(32), default="DISCOVERED"
    )  # DISCOVERED -> PROFILED -> VERIFIED -> REJECTED
    shortlist_note: Mapped[str | None] = mapped_column(Text)

    # Per-job fit override (defaults to candidate.fit_score)
    fit_score: Mapped[float | None] = mapped_column(Float)

    # User-facing hiring funnel for this job (see PIPELINE_STAGES).
    stage: Mapped[str] = mapped_column(String(32), default="SOURCED")

    # Outreach workflow (manual, LinkedIn-first).
    outreach_status: Mapped[str] = mapped_column(
        String(32), default="NOT_CONTACTED"
    )
    outreach_channel: Mapped[str | None] = mapped_column(String(20))
    outreach_message: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Reserved for multi-user; see migration 0006.
    owner_id: Mapped[str | None] = mapped_column(String(64), index=True)

    job: Mapped["JobDescription"] = relationship()
    candidate: Mapped["CandidateProfile"] = relationship(
        back_populates="jobs"
    )
