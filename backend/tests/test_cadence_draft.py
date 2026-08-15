"""Reply analysis (3.3): reading a pasted candidate reply.

The LLM path is exercised by stubbing ``chat_json``; the no-LLM fallback is
exercised by leaving it returning None. Both must classify interest well enough
that the funnel status and the cadence stop rules work.
"""

import pytest

from app.models import CandidateProfile, JobDescription
from app.services import cadence_draft

pytestmark = pytest.mark.asyncio


def _profile() -> CandidateProfile:
    return CandidateProfile(full_name="Asha Rao", dedupe_key="r1")


def _job() -> JobDescription:
    return JobDescription(title="Backend Engineer", raw_text="JD", status="SOURCING")


async def test_llm_reply_analysis_extracts_facts(monkeypatch):
    async def fake_chat_json(system, user, *, model=None):
        return {
            "status": "INTERESTED",
            "declined": False,
            "notice_period": "2 months",
            "salary_expectation": "30 LPA",
            "email": "asha@personal.test",
            "phone": "+91 90000 00000",
            "summary": "Keen, 2 month notice.",
            "suggested_reply": "Great — when are you free to chat?",
        }

    monkeypatch.setattr(cadence_draft, "chat_json", fake_chat_json)

    out = await cadence_draft.analyze_reply(
        "Yes I'm interested! 2 months notice, expecting 30 LPA.",
        job=_job(),
        profile=_profile(),
    )
    assert out["status"] == "INTERESTED"
    assert out["declined"] is False
    assert out["notice_period"] == "2 months"
    assert out["salary_expectation"] == "30 LPA"
    assert out["email"] == "asha@personal.test"
    assert out["suggested_reply"]


async def test_llm_decline_forces_rejected_status(monkeypatch):
    async def fake_chat_json(system, user, *, model=None):
        return {"status": "RESPONDED", "declined": True}

    monkeypatch.setattr(cadence_draft, "chat_json", fake_chat_json)
    out = await cadence_draft.analyze_reply(
        "No thanks.", job=_job(), profile=_profile()
    )
    # A declared decline overrides whatever status the model returned.
    assert out["declined"] is True
    assert out["status"] == "REJECTED"


async def test_fallback_detects_a_hard_no(monkeypatch):
    async def none_chat_json(system, user, *, model=None):
        return None

    monkeypatch.setattr(cadence_draft, "chat_json", none_chat_json)
    out = await cadence_draft.analyze_reply(
        "Please remove me, not interested.", job=_job(), profile=_profile()
    )
    assert out["declined"] is True
    assert out["status"] == "REJECTED"


async def test_fallback_marks_neutral_reply_as_responded(monkeypatch):
    async def none_chat_json(system, user, *, model=None):
        return None

    monkeypatch.setattr(cadence_draft, "chat_json", none_chat_json)
    out = await cadence_draft.analyze_reply(
        "Sure, tell me more about the role.", job=_job(), profile=_profile()
    )
    assert out["declined"] is False
    assert out["status"] == "RESPONDED"


async def test_followup_draft_falls_back_per_step(monkeypatch):
    async def none_chat_json(system, user, *, model=None):
        return None

    monkeypatch.setattr(cadence_draft, "chat_json", none_chat_json)
    body1, subject = await cadence_draft.followup_draft(_job(), _profile(), step=1)
    body3, _ = await cadence_draft.followup_draft(_job(), _profile(), step=3)
    assert "Asha" in body1
    assert subject and subject.startswith("Re:")
    # Different steps say different things (last one closes the loop).
    assert body1 != body3
