from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ContactInfoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str | None
    phone: str | None
    source_method: str
    is_verified: bool
    confidence_score: float
    gravatar_avatar_url: str | None


class CandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    headline: str | None = None
    current_company: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    ai_summary: str | None = None
    fit_score: float = 0.0
    fit_rationale: str | None = None
    raw_data: dict[str, Any] | None = None
    created_at: datetime

    @field_validator("fit_score", mode="before")
    @classmethod
    def _coerce_fit_score(cls, v: Any) -> float:
        return v if isinstance(v, (int, float)) else 0.0


class CandidateDetail(CandidateRead):
    contacts: list[ContactInfoRead] = Field(default_factory=list)
    raw_bio: str | None = None


class CandidateList(BaseModel):
    items: list[CandidateRead]
    total: int


class CandidateShortlistPatch(BaseModel):
    status: str | None = None
    shortlist_note: str | None = None
    fit_score: float | None = None


class JobCandidateRead(CandidateRead):
    """A candidate as seen inside a job: candidate fields + per-job pipeline,
    outreach workflow, and which contact channels are available."""

    stage: str
    outreach_status: str
    outreach_channel: str | None = None
    outreach_message: str | None = None
    shortlist_note: str | None = None
    # How this candidate entered the job. "INTERNAL_POOL" means they were recycled
    # from the Talent Lake (already found on a previous run) rather than freshly
    # discovered — the UI marks them so a recruiter never mistakes a recycled
    # profile for a new find (4.1).
    source_channel: str = "UNKNOWN"
    has_email: bool = False
    has_verified_email: bool = False
    has_phone: bool = False
