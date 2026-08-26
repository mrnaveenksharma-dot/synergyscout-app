from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)


class ContactInfoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str | None
    phone: str | None
    source_method: str
    is_verified: bool
    confidence_score: float
    gravatar_avatar_url: str | None


class SourcingTrail(BaseModel):
    """A brief, plain-language account of how one profile was sourced (#29).

    Three human-readable lines the profile card shows so the user can see, at a
    glance, whether a candidate was found for free or only after paying, how
    their page was read, and how their email was obtained.
    """

    search: str
    fetch: str
    contact: str
    search_paid: bool = False
    fetch_source: str | None = None
    contact_method: str | None = None
    contact_verified: bool = False


class ScreeningQuestion(BaseModel):
    """One suggested screening question plus what a good answer reveals."""

    question: str
    why: str = ""


class AIBriefing(BaseModel):
    """A recruiter-ready, JD-aware briefing shown in the profile drawer.

    Generated at profiling time by mapping the candidate against the role. The
    one-line ``ai_summary`` stays for cards and dashboard rows; this is the
    deeper read a recruiter uses to prepare for a screening call. Absent (the
    typed field stays ``None``) for candidates profiled before it existed or
    when no LLM was configured.
    """

    overview: str = ""
    strengths: list[str] = Field(default_factory=list)
    skills_to_verify: list[str] = Field(default_factory=list)
    screening_questions: list[ScreeningQuestion] = Field(default_factory=list)
    gap: str | None = None


class OutreachPriority(BaseModel):
    """Who to reach out to next: a 0-100 receptiveness score + why.

    Computed at profiling time from the parsed profile (the explicit
    open-to-work banner, current-role tenure, the person's own job-change
    cadence, and employment gaps). ``tier`` is the plain-language bucket the
    UI badges; ``reason`` is the single strongest signal that drove the score.
    Absent for candidates profiled before this existed.
    """

    score: int = 0
    tier: str = "warm"
    tier_label: str = "Warm"
    reason: str = ""
    signals: list[str] = Field(default_factory=list)
    confidence: str = "low"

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
    # A recruiter-ready, JD-aware briefing (overview, strengths, skills to
    # verify, screening questions). Null when never generated.
    ai_briefing: AIBriefing | None = None
    raw_data: dict[str, Any] | None = None
    # Lifted out of ``raw_data`` so the UI has a typed field instead of reaching
    # into a free-form JSONB blob (#29/#30). Absent on candidates profiled before
    # the trail existed.
    sourcing_trail: SourcingTrail | None = None
    # Who to reach out to next (score + tier + reason). Lifted from
    # ``raw_data['outreach_priority']`` the same way. Absent for candidates
    # profiled before scoring existed.
    outreach_priority: OutreachPriority | None = None
    created_at: datetime

    @field_validator("fit_score", mode="before")
    @classmethod
    def _coerce_fit_score(cls, v: Any) -> float:
        return v if isinstance(v, (int, float)) else 0.0

    @model_validator(mode="after")
    def _lift_sourcing_trail(self) -> "CandidateRead":
        """Surface ``raw_data['sourcing_trail']`` as the typed field.

        The pipeline stores the trail inside the candidate's ``raw_data`` JSONB
        (there is no dedicated column), so it arrives here nested. Lift it once,
        defensively — a malformed blob leaves the field ``None`` rather than
        failing the whole response.
        """
        if self.sourcing_trail is None and isinstance(self.raw_data, dict):
            raw = self.raw_data.get("sourcing_trail")
            if isinstance(raw, dict):
                try:
                    self.sourcing_trail = SourcingTrail.model_validate(raw)
                except ValidationError:  # pragma: no cover - defensive
                    self.sourcing_trail = None
        if self.outreach_priority is None and isinstance(self.raw_data, dict):
            rp = self.raw_data.get("outreach_priority")
            if isinstance(rp, dict):
                try:
                    self.outreach_priority = OutreachPriority.model_validate(rp)
                except ValidationError:  # pragma: no cover - defensive
                    self.outreach_priority = None
        return self


class CandidateJobLink(BaseModel):
    """A job this candidate is linked to, with the per-job outreach state.

    The candidate page uses this so the "Reach out" panel knows which job to
    draft/send under (the outreach API is scoped to a job + candidate).
    """

    model_config = ConfigDict(from_attributes=True)

    job_id: str
    job_title: str
    stage: str
    outreach_status: str
    outreach_channel: str | None = None
    outreach_message: str | None = None


class CandidateDetail(CandidateRead):
    contacts: list[ContactInfoRead] = Field(default_factory=list)
    raw_bio: str | None = None
    # Which jobs this candidate belongs to, newest first, so the profile page
    # can offer "Reach out" scoped to a job. Empty for pool-only candidates.
    jobs: list[CandidateJobLink] = Field(default_factory=list)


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
