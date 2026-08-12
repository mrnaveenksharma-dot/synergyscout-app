"""Tests for the per-job pipeline / outreach workflow."""

from app.api.v1.endpoints.jobs import _candidate_link_dict, _fallback_outreach
from app.models import CandidateProfile, ContactInfo, JobCandidate, JobDescription
from app.models.job_candidate import OUTREACH_STATUSES, PIPELINE_STAGES


def _profile_with_contacts(**kwargs) -> CandidateProfile:
    return CandidateProfile(full_name="Ada Lovelace", **kwargs)


def test_pipeline_stages_ordered():
    assert list(PIPELINE_STAGES) == [
        "SOURCED",
        "SCREENING",
        "OUTREACH",
        "INTERVIEW",
        "OFFER",
        "HIRED",
    ]


def test_link_dict_detects_contact_channels():
    profile = _profile_with_contacts(
        contacts=[
            ContactInfo(
                email="ada@example.com",
                is_verified=True,
                confidence_score=0.95,
                source_method="HUNTER_PATTERN",
            ),
            ContactInfo(
                email="ada.guess@example.com",
                is_verified=False,
                confidence_score=0.5,
                source_method="REGEX",
            ),
        ]
    )
    link = JobCandidate(stage="OUTREACH", outreach_status="CONTACTED", outreach_channel="LINKEDIN")
    out = _candidate_link_dict(profile, link)
    assert out["stage"] == "OUTREACH"
    assert out["has_email"] is True
    assert out["has_verified_email"] is True
    assert out["has_phone"] is False


def test_link_dict_prefers_job_fit_override():
    profile = _profile_with_contacts(contacts=[], fit_score=70.0)
    link = JobCandidate(fit_score=91.0)
    assert _candidate_link_dict(profile, link)["fit_score"] == 91.0
    link_no_override = JobCandidate(fit_score=None)
    assert _candidate_link_dict(profile, link_no_override)["fit_score"] == 70.0


def test_fallback_outreach_mentions_name_company_and_role():
    job = JobDescription(title="Senior Backend Engineer", raw_text="x", parsed_skills=["Python"])
    profile = _profile_with_contacts(
        contacts=[],
        headline="Staff Engineer",
        current_company="Acme",
    )
    msg = _fallback_outreach(job, profile)
    assert "Ada" in msg
    assert "Acme" in msg
    assert "Senior Backend Engineer" in msg