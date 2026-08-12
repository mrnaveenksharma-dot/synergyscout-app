import pytest

from app.services import jd_parser


def test_heuristic_parse_extracts_skills():
    jd = """Senior Python Backend Engineer
    We are looking for a senior engineer with 5 years of experience.
    Strong Python, FastAPI, PostgreSQL, Docker, AWS. Location: Bangalore
    """
    parsed = jd_parser._heuristic_parse(jd)
    assert parsed.years_experience == 5
    assert "python" in str(parsed.skills).lower()
    assert parsed.location_constraints and "bangalore" in parsed.location_constraints.lower()
    assert parsed.xray_queries


@pytest.mark.asyncio
async def test_parse_job_description_works_without_llm(monkeypatch):
    """Must degrade gracefully when no LLM is configured."""

    async def fake_chat_json(*args, **kwargs):
        return None

    monkeypatch.setattr(jd_parser, "chat_json", fake_chat_json)
    parsed = await jd_parser.parse_job_description(
        "React Developer with TypeScript, 3 years, Remote"
    )
    assert parsed.title
    assert parsed.xray_queries
    assert parsed.skills
