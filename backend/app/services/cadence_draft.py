"""LLM copy for the cadence: follow-up drafts and reply analysis (3.3/3.4).

Kept separate from :mod:`app.services.cadence` (the state machine) and
:mod:`app.services.outreach` (the transport) so the prompts live in one place
and every function degrades to a deterministic result when no LLM is configured
— the same discipline as :func:`app.utils.llm.chat_json`.
"""

from __future__ import annotations

import logging

from app.models import CandidateProfile, JobDescription
from app.utils.llm import chat_json

logger = logging.getLogger(__name__)

# Each follow-up must say something *new*, so the fallback copy is keyed by step
# rather than repeating the opener. Step is 1-based (1 = first follow-up).
_FALLBACKS = {
    1: (
        "Hi {first}, just following up on my note about the {title} role — I "
        "know inboxes get busy. Would you be open to a quick chat this week?"
    ),
    2: (
        "Hi {first}, still keen to tell you about the {title} opening — it lines "
        "up well with your background. Even a quick no is helpful so I know where "
        "you stand."
    ),
    3: (
        "Hi {first}, last note from me on the {title} role — if now isn't the "
        "right time I completely understand. Happy to stay in touch for the "
        "future either way."
    ),
}


def _fallback(profile: CandidateProfile, job: JobDescription | None, step: int) -> str:
    first = (profile.full_name or "there").split()[0]
    title = job.title if job else "role"
    template = _FALLBACKS.get(step, _FALLBACKS[3])
    return template.format(first=first, title=title)


async def followup_draft(
    job: JobDescription | None,
    profile: CandidateProfile,
    *,
    step: int,
) -> tuple[str, str | None]:
    """Draft follow-up number ``step`` (1-based). Returns ``(body, subject)``.

    The subject is only meaningful for email; it threads the follow-up onto the
    opener ("Re: ...") so it reads as one conversation.
    """
    title = job.title if job else "the role"
    subject = f"Re: Opportunity — {title}"

    system = (
        "You write short, warm recruiter follow-up messages. This is follow-up "
        f"number {step} after an opener the candidate has not replied to. Say "
        "something new — do not repeat the opener. 2-3 sentences, one clear ask, "
        "no pressure, no guilt-tripping, no emoji, no hashtags. On the final "
        "follow-up, gracefully offer to close the loop. Never mention being a "
        'bot or AI. Return JSON with a single "message" field.'
    )
    user = (
        f"Job: {title}\n"
        f"Candidate: {profile.full_name}\n"
        f"Current role: {profile.headline or 'n/a'}\n"
        f"Follow-up number: {step}\n\n"
        "Write the follow-up message."
    )
    result = await chat_json(system, user)
    if result and isinstance(result, dict) and result.get("message"):
        return str(result["message"]).strip(), subject
    return _fallback(profile, job, step), subject


# --- Reply analysis (3.3) -------------------------------------------------

# The status the candidate's funnel should move to based on their reply.
REPLY_STATUSES = ("RESPONDED", "INTERESTED", "REJECTED")


def _fallback_reply_analysis(reply_text: str) -> dict:
    """A no-LLM read of a reply: detect a hard no, otherwise mark RESPONDED.

    Deliberately conservative — it never guesses a salary or notice period,
    it only classifies interest well enough that the funnel and the cadence
    stop rules still work without an LLM.
    """
    low = reply_text.lower()
    declined = any(
        phrase in low
        for phrase in (
            "not interested",
            "no thanks",
            "no thank you",
            "not looking",
            "please remove",
            "unsubscribe",
            "stop contacting",
            "not the right time",
        )
    )
    status = "REJECTED" if declined else "RESPONDED"
    return {
        "status": status,
        "declined": declined,
        "notice_period": None,
        "salary_expectation": None,
        "email": None,
        "phone": None,
        "summary": "",
        "suggested_reply": "",
    }


async def analyze_reply(
    reply_text: str,
    *,
    job: JobDescription | None,
    profile: CandidateProfile,
) -> dict:
    """Read a pasted reply: classify it, pull out facts, draft a response.

    Returns a dict with ``status`` (RESPONDED/INTERESTED/REJECTED), ``declined``
    (a hard no — stops the cadence permanently), extracted ``notice_period`` /
    ``salary_expectation`` / ``email`` / ``phone`` (any may be None), a short
    ``summary``, and a ``suggested_reply`` the user can edit and send.
    Degrades to a keyword read when no LLM is configured.
    """
    title = job.title if job else "the role"
    system = (
        "You are a recruiting assistant reading a candidate's reply to outreach. "
        "Classify their interest and extract any concrete facts. Return JSON with "
        "these fields: "
        '"status" (one of RESPONDED, INTERESTED, REJECTED — INTERESTED only if '
        "they clearly want to proceed, REJECTED if they decline), "
        '"declined" (true only for a clear no / not interested / remove me), '
        '"notice_period" (e.g. "2 months", or null), '
        '"salary_expectation" (as written, or null), '
        '"email" (if they shared one, else null), '
        '"phone" (if they shared one, else null), '
        '"summary" (one sentence), '
        '"suggested_reply" (a short, warm reply the recruiter can send; empty '
        "string if they declined)."
    )
    user = (
        f"Role being discussed: {title}\n"
        f"Candidate: {profile.full_name}\n\n"
        f"Their reply:\n{reply_text}"
    )
    result = await chat_json(system, user)
    if not (result and isinstance(result, dict)):
        return _fallback_reply_analysis(reply_text)

    status = str(result.get("status") or "RESPONDED").upper()
    if status not in REPLY_STATUSES:
        status = "RESPONDED"
    declined = bool(result.get("declined")) or status == "REJECTED"
    return {
        "status": "REJECTED" if declined else status,
        "declined": declined,
        "notice_period": result.get("notice_period") or None,
        "salary_expectation": result.get("salary_expectation") or None,
        "email": result.get("email") or None,
        "phone": result.get("phone") or None,
        "summary": str(result.get("summary") or "").strip(),
        "suggested_reply": str(result.get("suggested_reply") or "").strip(),
    }
