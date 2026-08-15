"""Step 3 of the pipeline: candidate profile normalizer.

Turns heterogeneous raw sources (Exa text, Crawl4AI markdown, GitHub API
payloads) into a single structured 3D JSON object used across the app.
"""

import logging
import re
from typing import Any

from app.core.urls import canonical_url
from app.services.linkedin_profile import parse_linkedin_markdown

logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-]+")
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9\-]+)/?")


def _guess_name(text: str) -> str | None:
    """Heuristic: first paragraph of a profile is usually the name."""
    if not text:
        return None
    first_lines = [l for l in text.splitlines() if l.strip()]
    for line in first_lines[:3]:
        cleaned = line.strip().strip("-").strip()
        if 2 <= len(cleaned.split()) <= 4 and not re.search(r"[\d@/|•]", cleaned):
            return cleaned
    return None


def _guess_headline(text: str) -> str | None:
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    for line in lines[1:6]:
        if re.search(r"(?i)engineer|developer|scientist|manager|architect|designer|founder|lead", line):
            return line[:150]
    return None


def normalize_candidate(
    *,
    raw_content: str,
    source: str,
    url: str | None,
    github_profile: dict[str, Any] | None = None,
    people_record: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the 3D normalized candidate object.

    Returns a dict with the shape consumed by CandidateProfile.
    """
    text = raw_content or ""
    emails = list(dict.fromkeys(EMAIL_RE.findall(text)))  # dedupe, keep order
    linkedin = url if url and "linkedin.com/in/" in url else None
    if not linkedin:
        m = LINKEDIN_RE.search(text)
        if m:
            linkedin = m.group(0)

    github_url = None
    github_username = None
    if github_profile:
        github_username = github_profile.get("login")
        github_url = github_profile.get("html_url")
    if not github_url:
        m = GITHUB_RE.search(text)
        if m:
            github_username = m.group(1)
            github_url = f"https://github.com/{m.group(1)}"

    gp = github_profile or {}
    pr = people_record or {}
    provider_name = pr.get("full_name") or pr.get("name")

    # Fold provider-discovered emails into the regex-mined set.
    provider_emails = [
        e for e in (pr.get("emails_found") or []) if EMAIL_RE.match(e)
    ]
    emails = list(dict.fromkeys([*emails, *provider_emails]))

    # If the raw content is a LinkedIn profile rendered as markdown (Exa),
    # parse the full LinkedIn-style structure into raw_data["linkedin"].
    linkedin_profile: dict[str, Any] = {}
    is_linkedin_source = source in ("EXA", "EXA_SEARCH", "LINKEDIN") or bool(
        linkedin or pr.get("linkedin_url")
    )
    if is_linkedin_source and text.strip():
        try:
            linkedin_profile = parse_linkedin_markdown(text)
        except Exception as exc:  # pragma: no cover - parser is defensive
            logger.warning("linkedin parse failed: %s", exc)

    # Let structured parsing win for the primary display fields.
    li = linkedin_profile or {}
    full_name = (
        li.get("name")
        or provider_name
        or gp.get("name")
        or _guess_name(text)
        or (github_username or "Unknown Candidate")
    )
    headline = (
        li.get("headline")
        or pr.get("headline")
        or pr.get("job_title")
        or gp.get("bio")
        or _guess_headline(text)
    )
    location = (
        li.get("location")
        or pr.get("location")
        or gp.get("location")
    )
    company = (
        li.get("experience", [{}])[0].get("company")
        if (li.get("experience") or []) and li["experience"][0].get("company")
        else pr.get("current_company")
        or gp.get("company")
    )
    if company and company.startswith("@"):
        company = company[1:]

    normalized: dict[str, Any] = {
        "full_name": full_name,
        "headline": headline,
        "current_company": company,
        "location": location,
        # Canonical from the moment they enter the system: these two become the
        # candidate's identity key, so "/in/jane-doe/" and "/in/jane-doe" must not
        # be able to produce two different keys for one person.
        "linkedin_url": canonical_url(linkedin or pr.get("linkedin_url")),
        "github_url": canonical_url(github_url),
        "portfolio_url": None,
        "raw_bio": text[:20000],
        "emails_found": emails,
        "source": source,
        "source_url": canonical_url(url or pr.get("source_url")),
        "github_username": github_username,
        "github_meta": github_profile or {},
        "people_meta": pr,
        "linkedin_profile": linkedin_profile or {},
    }
    logger.info(
        "normalized candidate %r (emails=%d, exp=%d, skills=%d) from %s",
        full_name,
        len(emails),
        len(linkedin_profile.get("experience", [])),
        len(linkedin_profile.get("skills", [])),
        source,
    )
    return normalized
