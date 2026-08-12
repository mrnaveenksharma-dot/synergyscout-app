from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class JobCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    raw_text: str = Field(..., min_length=1)
    location_constraints: str = Field(..., min_length=1)


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    location_constraints: str | None
    status: str
    progress: int
    parsed_skills: dict[str, Any] | None = None
    generated_xray_queries: list[str] | None = None
    boolean_buckets: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime


class JobList(BaseModel):
    items: list[JobRead]
    total: int


class JobDetail(JobRead):
    raw_text: str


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
