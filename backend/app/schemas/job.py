from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class JobCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    raw_text: str = Field(..., min_length=1)
    location_constraints: str = Field(..., min_length=1)
    target_candidates: int = Field(default=20, ge=1, le=100)


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    location_constraints: str | None
    target_candidates: int = 20
    status: str
    progress: int
    parsed_skills: dict[str, Any] | None = None
    inferred_skills: dict[str, Any] | None = None
    generated_xray_queries: list[str] | None = None
    boolean_buckets: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime


class JobList(BaseModel):
    items: list[JobRead]
    total: int


class JobDetail(JobRead):
    raw_text: str


class JobSkillsUpdate(BaseModel):
    """Replace the AI-inferred skills for a job and rebuild its Boolean search.

    Used by the job page when the recruiter removes a skill the AI guessed wrong.
    Same ``{category: [skills]}`` shape as ``parsed_skills``; the stated skills
    are never touched.
    """

    inferred_skills: dict[str, list[str]] = Field(default_factory=dict)


class JobCandidateStagePatch(BaseModel):
    """Update a candidate's pipeline stage / outreach state within a job."""

    stage: str | None = None
    outreach_status: str | None = None
    outreach_channel: str | None = None
    outreach_message: str | None = None
    shortlist_note: str | None = None


class JobFunnel(BaseModel):
    """Per-stage counts for one job's pipeline."""

    job_id: str
    job_title: str
    total: int
    stages: dict[str, int]
    outreach: dict[str, int]


class OutreachSendRequest(BaseModel):
    """Send (email) or log-as-sent (LinkedIn/WhatsApp) one outbound message."""

    channel: str = Field(..., description="EMAIL | LINKEDIN | WHATSAPP")
    body: str = Field(..., min_length=1)
    subject: str | None = Field(default=None, max_length=500)


class OutreachEventRead(BaseModel):
    """One message in a candidate's outreach timeline for a job."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    channel: str
    direction: str
    status: str
    subject: str | None
    body: str | None
    to_address: str | None
    provider: str | None
    provider_message_id: str | None
    error: str | None
    sent_at: datetime | None
    created_at: datetime


class OutreachReplyRequest(BaseModel):
    """Paste what the candidate wrote back; the AI reads it (3.3)."""

    text: str = Field(..., min_length=1, description="The candidate's reply, pasted verbatim")
    channel: str = Field(default="EMAIL", description="EMAIL | LINKEDIN | WHATSAPP")


class OutreachReplyResult(BaseModel):
    """What the AI made of a pasted reply, plus the recorded inbound event."""

    status: str
    declined: bool
    notice_period: str | None
    salary_expectation: str | None
    email: str | None
    phone: str | None
    summary: str
    suggested_reply: str
    event: OutreachEventRead


class OutreachEnrollmentRead(BaseModel):
    """A candidate's position in the follow-up cadence for a job."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    state: str
    step_index: int
    next_send_at: datetime | None
    channel: str
    stop_reason: str | None

