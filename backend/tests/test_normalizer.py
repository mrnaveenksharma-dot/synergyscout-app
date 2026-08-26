
from app.services import normalizer
from app.services.linkedin_profile import parse_linkedin_markdown


def test_normalize_github_profile():
    normalized = normalizer.normalize_candidate(
        raw_content="",
        source="GITHUB",
        url="https://github.com/janedoe",
        github_profile={
            "login": "janedoe",
            "name": "Jane Doe",
            "bio": "Backend engineer, Python",
            "location": "Bangalore, India",
            "company": "@acme",
            "html_url": "https://github.com/janedoe",
        },
    )
    assert normalized["full_name"] == "Jane Doe"
    assert normalized["current_company"] == "acme"
    assert normalized["github_url"] == "https://github.com/janedoe"
    assert normalized["location"] == "Bangalore, India"


def test_normalize_extracts_emails_from_bio():
    normalized = normalizer.normalize_candidate(
        raw_content="Senior engineer at Acme. Contact: jane@acme.io",
        source="EXA",
        url="https://linkedin.com/in/janedoe",
        github_profile=None,
    )
    assert normalized["emails_found"] == ["jane@acme.io"]
    assert normalized["linkedin_url"] == "https://linkedin.com/in/janedoe"


# ---------------------------------------------------------------------------
# #31 — a free open-web profile must carry the same structured fields as a
# paid LinkedIn one. "It shouldn't be that the free one looks empty while the
# paid one looks full." The LinkedIn text is parsed from its fixed markdown
# shape by the normalizer; every other source is parsed upstream by the LLM
# extractor and handed in as ``structured_profile`` — this pins that both
# paths land the same fields on the candidate card.
# ---------------------------------------------------------------------------

_LINKEDIN_MD = """# Priya Nair

Senior Backend Engineer @ Razorpay

Bengaluru, Karnataka, India (IN)

## About

Payments infrastructure at scale.

## Experience

### Senior Backend Engineer - [Razorpay](https://www.linkedin.com/company/razorpay) (Current)

Jan 2024 - Present in Bengaluru

- Built the settlements ledger

## Skills

Python, Go, PostgreSQL, Kafka
"""


def test_is_linkedin_source_distinguishes_sources():
    assert normalizer.is_linkedin_source(
        source="EXA", url="https://linkedin.com/in/priya-nair"
    )
    assert normalizer.is_linkedin_source(
        source="CRAWL4AI", url="https://priyanair.dev", people_record={"linkedin_url": "x"}
    )
    # A plain open-web crawl with no LinkedIn signal is NOT a LinkedIn source —
    # it is exactly the case that needs the LLM extractor for parity.
    assert not normalizer.is_linkedin_source(
        source="CRAWL4AI", url="https://priyanair.dev"
    )


def test_open_web_profile_matches_linkedin_profile_shape():
    """A crawl4ai/open-web candidate carrying a pre-extracted structured profile
    ends up with the same populated fields (headline, company, skills, experience)
    as a LinkedIn candidate parsed from markdown — no emptier card for the free
    source (#31)."""
    linkedin = normalizer.normalize_candidate(
        raw_content=_LINKEDIN_MD,
        source="EXA",
        url="https://linkedin.com/in/priya-nair",
    )

    # The same person, reached over the free open web. The LLM extractor (run in
    # the pipeline) produced this structured profile in the parser's shape.
    extracted = parse_linkedin_markdown(_LINKEDIN_MD)  # same shape the LLM emits
    open_web = normalizer.normalize_candidate(
        raw_content="Priya Nair — personal site. Backend engineer.",
        source="CRAWL4AI",
        url="https://priyanair.dev",
        structured_profile=extracted,
    )

    # Both cards carry the same structured richness.
    for field in ("full_name", "headline", "current_company"):
        assert linkedin[field] == open_web[field], field
    assert linkedin["linkedin_profile"]["skills"] == open_web["linkedin_profile"]["skills"]
    assert (
        len(linkedin["linkedin_profile"]["experience"])
        == len(open_web["linkedin_profile"]["experience"])
    )
    # And the open-web card is genuinely full, not just equal-to-empty.
    assert open_web["linkedin_profile"]["skills"]
    assert open_web["linkedin_profile"]["experience"]
    assert open_web["current_company"] == "Razorpay"


def test_structured_profile_ignored_for_linkedin_source():
    """LinkedIn text owns its own parse; a stray ``structured_profile`` must not
    override the markdown the normalizer reads for a LinkedIn source."""
    normalized = normalizer.normalize_candidate(
        raw_content=_LINKEDIN_MD,
        source="EXA",
        url="https://linkedin.com/in/priya-nair",
        structured_profile={"name": "WRONG", "skills": ["nope"]},
    )
    assert normalized["full_name"] == "Priya Nair"
    assert "nope" not in normalized["linkedin_profile"]["skills"]


async def test_parse_profile_via_llm_coerces_and_degrades(monkeypatch):
    """The LLM extractor forces arbitrary JSON into the parser's exact shape, and
    a missing LLM degrades to an empty profile instead of raising."""
    from app.services import linkedin_profile

    async def fake_chat_json(system, user, *, model=None):
        return {
            "name": "  Priya Nair ",
            "headline": "Backend Engineer",
            "skills": ["Python", "  ", 42, "Go"],  # blanks/non-strings dropped
            "experience": [{"role": "Engineer", "company": "Razorpay"}, "junk"],
            "education": "not a list",  # coerced to []
        }

    monkeypatch.setattr("app.utils.llm.chat_json", fake_chat_json)
    profile = await linkedin_profile.parse_profile_via_llm("some web text")
    assert profile["name"] == "Priya Nair"
    assert profile["skills"] == ["Python", "Go"]
    assert profile["experience"] == [
        {"role": "Engineer", "company": "Razorpay", "description": ""}
    ]
    assert profile["education"] == []

    async def no_llm(system, user, *, model=None):
        return None

    monkeypatch.setattr("app.utils.llm.chat_json", no_llm)
    empty = await linkedin_profile.parse_profile_via_llm("text")
    assert empty == linkedin_profile._EMPTY_PROFILE
    assert empty is not linkedin_profile._EMPTY_PROFILE  # a copy, not the shared dict

    # No text in, no LLM call needed.
    assert await linkedin_profile.parse_profile_via_llm("") == linkedin_profile._EMPTY_PROFILE
