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


def test_leading_filler_adjectives_are_stripped_from_the_title():
    """"We are looking for an experienced Senior ML Engineer" put "experienced"
    at the front of the title. That pushed "Senior" out of the leading position,
    so the seniority prefix was no longer detected and the synonym-swapped title
    variants dropped it — the search then matched mid/junior engineers. The title
    must start with the real role words."""
    jd = (
        "We are looking for an experienced Senior Machine Learning Engineer "
        "to join our team. Python, PyTorch, LLM. Location: Bangalore."
    )
    parsed = jd_parser._heuristic_parse(jd)
    assert parsed.title == "Senior Machine Learning Engineer"
    # Every generated query keeps the seniority lock.
    for query in [*parsed.xray_queries, *parsed.xray_queries_tier2]:
        assert "Senior" in query, query


def test_strip_title_noise_is_a_no_op_on_a_clean_title():
    assert jd_parser._strip_title_noise("Senior Machine Learning Engineer") == (
        "Senior Machine Learning Engineer"
    )
    assert jd_parser._strip_title_noise("Backend Engineer") == "Backend Engineer"


# --- JD completion (Level B): thin JDs get inferred skills ---------------------


def test_a_thin_jd_gets_its_skills_completed():
    """"Senior ML Engineer, Python" names one skill. The role obviously implies
    more (PyTorch, deep learning, ...), so inference fills the gap — but the
    stated skill is never restated as an inferred one."""
    parsed = jd_parser._heuristic_parse(
        "Senior Machine Learning Engineer. Python. Location: Bangalore."
    )
    assert parsed.inferred_skills, "a thin ML JD should get inferred skills"
    inferred_flat = {
        t.lower() for terms in parsed.inferred_skills.values() for t in terms
    }
    stated_flat = {t.lower() for terms in parsed.skills.values() for t in terms}
    # Inference is purely additive — no stated skill leaks into the inferred set.
    assert inferred_flat.isdisjoint(stated_flat), (parsed.skills, parsed.inferred_skills)
    # The completed skills reach the Boolean search.
    all_flat = {t.lower() for terms in parsed.all_skills().values() for t in terms}
    assert "pytorch" in all_flat


def test_a_rich_jd_is_left_uncompleted():
    """A JD that already lists plenty of skills is the recruiter's own — the AI
    must not second-guess it, so nothing is inferred."""
    jd = (
        "Senior Backend Engineer. Python, FastAPI, Django, PostgreSQL, Redis, "
        "AWS, Docker, Kubernetes. Location: Bangalore."
    )
    parsed = jd_parser._heuristic_parse(jd)
    assert parsed.inferred_skills == {}


def test_inferred_skills_widen_the_boolean_search():
    """The inferred skills must actually change the queries — otherwise the
    completion is cosmetic. Compare with inference stripped out."""
    parsed = jd_parser._heuristic_parse(
        "Senior Machine Learning Engineer. Python. Location: Bangalore."
    )
    with_inference = jd_parser._build_boolean_queries(parsed)
    parsed.inferred_skills = {}
    without_inference = jd_parser._build_boolean_queries(parsed)
    assert with_inference != without_inference


def test_all_skills_is_stated_first_and_deduped():
    parsed = jd_parser.ParsedJob(
        title="ML Engineer",
        skills={"python": ["Python"], "ml": ["PyTorch"]},
        inferred_skills={"ml": ["PyTorch", "TensorFlow"], "cloud": ["Docker"]},
    )
    merged = parsed.all_skills()
    assert merged["ml"] == ["PyTorch", "TensorFlow"]  # stated PyTorch not duplicated
    assert merged["cloud"] == ["Docker"]
    assert merged["python"] == ["Python"]


def test_dedupe_inferred_drops_stated_skills_case_insensitively():
    stated = {"python": ["python"]}
    inferred = {"python": ["Python", "Django"], "ml": ["PyTorch"]}
    cleaned = jd_parser._dedupe_inferred(stated, inferred)
    assert cleaned == {"python": ["Django"], "ml": ["PyTorch"]}


def test_coerce_skill_map_tolerates_malformed_llm_output():
    assert jd_parser._coerce_skill_map({"backend": "Python"}) == {"backend": ["Python"]}
    assert jd_parser._coerce_skill_map({"backend": ["Python", 3, ""]}) == {
        "backend": ["Python", "3"]
    }
    assert jd_parser._coerce_skill_map(["Python"]) == {}
    assert jd_parser._coerce_skill_map(None) == {}


@pytest.mark.asyncio
async def test_llm_inferred_skills_are_used_and_kept_disjoint(monkeypatch):
    """When the LLM returns inferred_skills, they are trusted — but any overlap
    with the stated skills is stripped so the two sets stay disjoint."""

    async def fake_chat_json(*args, **kwargs):
        return {
            "title": "Senior ML Engineer",
            "seniority": "Senior",
            "skills": {"data_science": ["machine learning"]},
            "inferred_skills": {
                "data_science": ["machine learning", "PyTorch"],  # overlap + new
                "cloud": ["Docker"],
            },
        }

    monkeypatch.setattr(jd_parser, "chat_json", fake_chat_json)
    parsed = await jd_parser.parse_job_description("Senior ML Engineer")
    inferred_flat = {
        t.lower() for terms in parsed.inferred_skills.values() for t in terms
    }
    assert "pytorch" in inferred_flat
    assert "docker" in inferred_flat
    assert "machine learning" not in inferred_flat  # stated, so not re-inferred
