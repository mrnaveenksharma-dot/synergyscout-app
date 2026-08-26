"""Parse the markdown that Exa returns for LinkedIn profile pages into the
structured shape that mirrors a LinkedIn profile page.

Exa renders a LinkedIn public profile as markdown with a fixed pattern:

    # Full Name
    Headline
    City, State, Country (XX)
    500 connections • 2,193 followers
    ## About
    <bio paragraphs>
    Total Experience: N years
    ## Experience
    ### Role - [Company](url) (Current)
    <date range> in <location>
    - bullet
    - bullet
    Department: X • Level: Y
    ## Education
    ### Degree at [School](url)
    <date range>
    ## Skills
    skill • skill • skill

This parser turns that text into the nested ``linkedin`` object stored on
``CandidateProfile.raw_data`` and rendered by the candidate drawer.
"""

from __future__ import annotations

import re
from typing import Any

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

HEADER_RE = re.compile(r"^#\s+(.+)$")
CONNECTIONS_RE = re.compile(
    r"([\d,]+)\s+connections\s*[•·,]\s*([\d,]+)\s+followers", re.IGNORECASE
)

# The explicit "Open to work" signal LinkedIn renders as a green ring around the
# photo plus an "Open to work" panel under the name. Exa flattens that panel into
# text; the hashtag form (#OPENTOWORK) is what the photo-ring badge collapses to.
# We only trust an explicit on-page statement — never infer availability from a
# gap or a job change — so this pattern is intentionally narrow.
OPEN_TO_WORK_RE = re.compile(
    r"#?\s*open\s*to\s*work\b|open to new opportunities", re.IGNORECASE
)


def _detect_open_to_work(text: str) -> bool:
    """True only when the profile *explicitly* shows the open-to-work signal.

    Matches the green "#OPENTOWORK" photo ring and the "Open to work" panel
    LinkedIn puts under the name. Deliberately does not fire on prose like
    "we are open to working with..." — that needs the standalone banner phrase.
    """
    if not text:
        return False
    return bool(OPEN_TO_WORK_RE.search(text))


def _parse_header(text: str) -> dict[str, Any]:
    """Extract name, headline, location and connections from the first lines."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    out: dict[str, Any] = {}
    seen_name = False
    for line in lines:
        if "## " in line:
            break  # header is over once section headings begin
        m = HEADER_RE.match(line)
        if m:
            if not seen_name:
                out["name"] = m.group(1).strip()
                seen_name = True
            continue
        if not seen_name:
            continue
        cm = CONNECTIONS_RE.search(line)
        if cm:
            out["connections"] = int(cm.group(1).replace(",", ""))
            out["followers"] = int(cm.group(2).replace(",", ""))
        elif "(" in line and ")" in line and "•" not in line:
            out["location"] = line
        elif "headline" not in out:
            out["headline"] = line
    return out


# ---------------------------------------------------------------------------
# Section splitting
# ---------------------------------------------------------------------------


def _split_sections(text: str) -> dict[str, str]:
    """Split markdown into {SECTION_TITLE: body} for every `## Heading`."""
    sections: dict[str, str] = {}
    current: str | None = None
    buf: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+)$", line)
        if m:
            if current is not None:
                sections[current] = "\n".join(buf).strip()
            current = m.group(1).strip()
            buf = []
        elif current is not None:
            buf.append(line)
    if current is not None:
        sections[current] = "\n".join(buf).strip()
    return sections


# ---------------------------------------------------------------------------
# Experience
# ---------------------------------------------------------------------------


def _parse_date_range(line: str) -> dict[str, str]:
    """Best-effort split of 'Oct 2024 - Present (1y 9m) in Bengaluru, India'."""
    m = re.match(
        r"^(?P<range>.+?)(?:\s+in\s+(?P<location>.+))?$",
        line.strip(),
    )
    if not m:
        return {"period": line.strip(), "location": ""}
    period = m.group("range").strip()
    return {"period": period, "location": (m.group("location") or "").strip()}


def _parse_experience(body: str) -> list[dict[str, Any]]:
    """Parse the Experience section into a list of role entries.

    Handles both shapes Exa emits:
    - ``### Role - [Company](url) (Current)``  (single role)
    - ``### [Company](url)`` followed by ``#### Role`` lines (multiple roles
      at one company)

    Each role entry carries: role, company, company_url, is_current, period,
    location, and a ``description`` string of bullet points (the company blurb
    that follows — "X is a Software Development company…" — is dropped).
    """
    entries: list[dict[str, Any]] = []

    def _title_parts(heading: str) -> tuple[str, str, str]:
        """Return (role, company, company_url) from a heading line."""
        link = re.search(r"\[([^\]]+)\]\(([^)]+)\)", heading)
        display = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", heading)
        display = display.replace("(Current)", "").strip()
        company = link.group(1) if link else ""
        company_url = link.group(2) if link else ""
        if company and display != company:
            for sep in (" - ", " at ", " | "):
                if sep in display:
                    role, company_part = display.split(sep, 1)
                    company_part = company_part.strip()
                    if company_part and company_part.lower() == company.lower():
                        return role.strip(), company, company_url
                    if not company.lower():
                        return role.strip(), company_part, company_url
            return display, company, company_url
        if company:
            return "", company, company_url
        return display, company, company_url

    # Accumulate entries. A `###` heading starts a new company; a `####` line
    # (only under a company-only `###`) starts a new role within that company.
    # Any non-heading text is attributed to the most recently opened role.
    cur_company: dict[str, Any] | None = None
    cur_role: dict[str, Any] | None = None
    bullets: list[str] = []
    pending_period: str | None = None
    pending_location: str | None = None

    def _finish_role() -> None:
        nonlocal cur_role, bullets, pending_period, pending_location
        if cur_role is None:
            return
        if bullets:
            cur_role["description"] = "\n".join(bullets)
        entries.append(cur_role)
        cur_role = None
        bullets = []
        pending_period = None
        pending_location = None

    def _start_role(role: str) -> dict[str, Any]:
        """Open a new role and return it, so callers can set fields on it."""
        nonlocal cur_role
        _finish_role()
        cur_role = {
            "role": role,
            "company": (cur_company or {}).get("company", ""),
            "company_url": (cur_company or {}).get("company_url", ""),
            "is_current": False,
            "period": "",
            "location": "",
        }
        return cur_role

    for raw in body.splitlines():
        line = raw.strip()
        if not line:
            continue
        m3 = re.match(r"^###\s+(.+)$", line)
        m4 = re.match(r"^####\s+(.+)$", line)
        if m3:
            _finish_role()
            role, company, company_url = _title_parts(m3.group(1))
            cur_company = {
                "company": company,
                "company_url": company_url,
            }
            if role:
                _start_role(role)["is_current"] = "(Current)" in m3.group(1)
            else:
                cur_role = None  # roles arrive as #### lines below
        elif m4:
            role, _, _ = _title_parts(m4.group(1))
            _start_role(role)["is_current"] = "(Current)" in m4.group(1)
        elif cur_role is not None:
            # Attribute text to the open role.
            if re.match(r"^\s*-\s+", line) or line.startswith("• "):
                bullets.append(re.sub(r"^-\s+", "", line))
            elif " in " in line and re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|\d{4})\s*\d{4}|\d{4}\s*-\s*(Present|\d{4})", line):
                if not cur_role["period"]:
                    dr = _parse_date_range(line)
                    cur_role["period"] = dr["period"]
                    cur_role["location"] = dr["location"]
            elif line.startswith(("Department:", "Level:")):
                pass  # metadata, skip
            elif " is a " in line and len(line) > 40:
                pass  # company blurb, skip
            elif (
                not cur_role.get("description")
                and len(line) > 15
                and not cur_role["period"]
            ):
                # A short single-line role note (e.g. "Machine Learning and NLP")
                cur_role["period"] = line
        elif cur_company is not None:
            pass  # text under a company-only heading without roles yet

    _finish_role()
    return entries


# ---------------------------------------------------------------------------
# Education
# ---------------------------------------------------------------------------


def _parse_education(body: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw in body.splitlines():
        line = raw.strip()
        m = re.match(r"^###\s+(.+)$", line)
        if m:
            current = {}
            head = m.group(1)
            link = re.search(r"\[([^\]]+)\]\(([^)]+)\)", head)
            display = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", head)
            # "Bachelor of Technology - BTech, EE at School" -> split at ' at '
            m_at = re.search(r"^(.*?)\s+at\s+(.+)$", display, re.DOTALL)
            if m_at:
                current["degree"] = m_at.group(1).strip()
                current["school"] = m_at.group(2).strip()
            else:
                current["degree"] = display
                current["school"] = ""
            current["school_url"] = link.group(2) if link else ""
            current["period"] = ""
            entries.append(current)
        elif current and line:
            if not current.get("period") and re.search(r"\d{4}", line):
                current["period"] = _parse_date_range(line)["period"]
            elif not current.get("period"):
                # First non-date text — the education blurb; stop collecting.
                current["period"] = ""
                break
    return entries


# ---------------------------------------------------------------------------
# Skills & lists
# ---------------------------------------------------------------------------


def _parse_bullet_list(body: str) -> list[str]:
    """Parse 'a • b • c' and/or line-per-item lists into a plain list."""
    items: list[str] = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = re.split(r"\s*[•·]\s*", line)
        for p in parts:
            p = p.strip()
            if p:
                items.append(p)
    # Dedupe preserving order.
    return list(dict.fromkeys(items))


# ---------------------------------------------------------------------------
# Top-level entry point
# ---------------------------------------------------------------------------


def parse_linkedin_markdown(text: str | None) -> dict[str, Any]:
    """Parse Exa's LinkedIn markdown into a structured profile dict.

    ``None`` is accepted because callers pass a fetch result straight through
    and a failed fetch has no body; an empty dict means "nothing parsed".
    """
    if not text or not text.strip():
        return {}
    header = _parse_header(text)
    sections = _split_sections(text)

    profile: dict[str, Any] = {
        "name": header.get("name", ""),
        "headline": header.get("headline", ""),
        "location": header.get("location", ""),
        "connections": header.get("connections", 0),
        "followers": header.get("followers", 0),
        "open_to_work": _detect_open_to_work(text),
        "about": sections.get("About", ""),
        "experience": _parse_experience(sections.get("Experience", "")),
        "education": _parse_education(sections.get("Education", "")),
        "skills": _parse_bullet_list(sections.get("Skills", "")),
        "publications": _parse_bullet_list(sections.get("Publications", "")),
        "research_topics": _parse_bullet_list(sections.get("Research Topics", "")),
        "courses": _parse_bullet_list(sections.get("Courses", "")),
        "certifications": _parse_bullet_list(sections.get("Certifications", "")),
    }
    return profile


# ---------------------------------------------------------------------------
# LLM extraction — parity for non-LinkedIn sources (#31)
# ---------------------------------------------------------------------------

_EMPTY_PROFILE: dict[str, Any] = {
    "name": "",
    "headline": "",
    "location": "",
    "about": "",
    "experience": [],
    "education": [],
    "skills": [],
}

_EXTRACT_SYSTEM = (
    "You extract a professional profile from raw web-page text (a personal site, "
    "a GitHub page, a blog, a portfolio). Return ONLY a JSON object with these "
    "keys: name (string), headline (string, their role/title in one line), "
    "location (string), about (string, a short summary), skills (array of "
    "strings), experience (array of objects with keys role, company, "
    "description), education (array of objects with keys degree, school). "
    "Use empty string or empty array when the text does not state something — "
    "never invent an employer, a school, or a skill that is not in the text. "
    "The text may contain navigation menus and unrelated page chrome; ignore it."
)


def _coerce_profile(data: dict[str, Any] | None) -> dict[str, Any]:
    """Force the LLM's JSON into the exact shape ``parse_linkedin_markdown``
    returns, so a profile built from open-web text is indistinguishable in shape
    from one built from a LinkedIn page (#31). Anything malformed becomes empty
    rather than raising — a bad extraction must not sink the candidate."""
    if not isinstance(data, dict):
        return dict(_EMPTY_PROFILE)

    def _str(v: Any) -> str:
        return v.strip() if isinstance(v, str) else ""

    def _str_list(v: Any) -> list[str]:
        if not isinstance(v, list):
            return []
        return [s.strip() for s in v if isinstance(s, str) and s.strip()]

    experience: list[dict[str, str]] = []
    for role in data.get("experience") or []:
        if isinstance(role, dict):
            experience.append(
                {
                    "role": _str(role.get("role")),
                    "company": _str(role.get("company")),
                    "description": _str(role.get("description")),
                }
            )
    education: list[dict[str, str]] = []
    for edu in data.get("education") or []:
        if isinstance(edu, dict):
            education.append(
                {"degree": _str(edu.get("degree")), "school": _str(edu.get("school"))}
            )
    return {
        "name": _str(data.get("name")),
        "headline": _str(data.get("headline")),
        "location": _str(data.get("location")),
        "about": _str(data.get("about")),
        "experience": experience,
        "education": education,
        "skills": _str_list(data.get("skills")),
    }


async def parse_profile_via_llm(text: str | None) -> dict[str, Any]:
    """Structured profile from arbitrary web text, via the LLM (#31).

    LinkedIn pages have a fixed markdown shape that ``parse_linkedin_markdown``
    reads with regex; a personal site or GitHub README does not, so those free
    sources used to yield a profile with no skills and no experience — an emptier
    card than a paid LinkedIn hit for the same person. This gives them the same
    structured fields by asking the configured LLM to read the text.

    Degrades to an empty profile (not an error) when no LLM is configured, so a
    run with no OpenAI key still works exactly as before.
    """
    if not text or not text.strip():
        return dict(_EMPTY_PROFILE)
    from app.utils.llm import chat_json

    data = await chat_json(_EXTRACT_SYSTEM, text[:8000])
    if data is None:
        return dict(_EMPTY_PROFILE)
    return _coerce_profile(data)
