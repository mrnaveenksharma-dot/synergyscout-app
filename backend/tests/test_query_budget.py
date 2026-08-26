"""Google's 32-word query budget, and the generic-title crash (E1 + E5).

Google reads roughly the first 32 words of a query and silently discards the
rest. No error comes back — the search just answers a narrower question than the
one we asked. Before this, the flagship "precision query" was 66 words, so the
Bangalore location bucket, every negative and three of four skill groups sat in
the discarded tail: the query that looked most carefully built was really "senior
ML-ish title AND one of four GenAI terms", with no location filter and nothing
keeping job postings out of the results.

Measured baseline across the eight Tier-1 queries for the ML JD below: 66, 45,
46, 43, 43, 43, 22, 37 words. Seven of eight overflowed. Tier-2 was worse (58,
49, 50, 35) because nine country negatives spent ~11 words before any real
criteria. The single test at the top of this file — every query is <= the budget —
would have caught all of it.
"""

import pytest

from app.services import jd_parser
from app.services.jd_parser import ParsedJob, count_query_words

ML_JD = """Senior Machine Learning Engineer
We need 5+ years building production ML. Must have LLM, RAG, LangChain,
Fine-tuning, PyTorch, TensorFlow, Deep Learning, NLP, AWS, Docker, Kubernetes,
Python, FastAPI, PostgreSQL. Location: Bangalore.
No interns, students, freshers or trainees.
"""


def _all_queries(parsed: ParsedJob) -> list[str]:
    return [*parsed.xray_queries, *parsed.xray_queries_tier2]


# --------------------------------------------------------------------------
# The invariant. Every other test in this file explains one thing the budget
# is protecting; this one is the contract.
# --------------------------------------------------------------------------


def test_every_generated_query_fits_googles_word_budget():
    """The one test that would have caught the whole thing."""
    parsed = jd_parser._heuristic_parse(ML_JD)
    queries = _all_queries(parsed)
    assert queries
    for query in queries:
        assert count_query_words(query) <= jd_parser.QUERY_BODY_BUDGET, query


@pytest.mark.parametrize(
    "title",
    [
        "Senior Machine Learning Engineer",
        "Staff Backend Engineer",
        "Principal Site Reliability Engineer",
        "Lead Application Security Engineer",
        "Head of Data Science",
        "React Native Developer",
        "Engineer",
        "Developer",
        "Analyst",
    ],
)
def test_budget_holds_across_titles_that_expand_differently(title):
    """Title expansion is where the words go: a 5-variant OR-group of quoted
    four-word titles is 25 words before a single skill is named. Each of these
    titles expands through a different branch of ``_title_variants``."""
    parsed = ParsedJob(
        title=title,
        seniority="Senior",
        skills={
            "data_science": ["Machine Learning", "PyTorch", "TensorFlow", "NLP"],
            "cloud": ["AWS", "Docker", "Kubernetes", "Terraform"],
            "backend": ["Python", "FastAPI", "PostgreSQL", "Redis"],
            "devops": ["CI/CD", "Observability"],
        },
        location_constraints="Bangalore",
        location_strategy=jd_parser._location_strategy("Bangalore"),
        exclusions=["intern", "student", "fresher", "entry level"],
    )
    tier1 = jd_parser._build_boolean_queries(parsed)
    for query in [*tier1, *parsed.xray_queries_tier2]:
        assert count_query_words(query) <= jd_parser.QUERY_BODY_BUDGET, query


def test_the_scope_operator_is_counted_even_though_it_is_added_later():
    """``xray_search`` prepends ``site:linkedin.com/in/`` to every query it runs,
    so a query that measures exactly 32 words here arrives at Google as 33 and
    loses its last word. The budget the builder targets has to leave room."""
    assert jd_parser.QUERY_BODY_BUDGET < jd_parser.QUERY_WORD_BUDGET
    parsed = jd_parser._heuristic_parse(ML_JD)
    for query in _all_queries(parsed):
        with_scope = f"site:linkedin.com/in/ ({query})"
        assert count_query_words(with_scope) <= jd_parser.QUERY_WORD_BUDGET, query


# --------------------------------------------------------------------------
# What survives when the budget bites. Fitting a query is a series of trades,
# and these pin which ones we chose: location and the job-board negative are
# worth more than a fourth skill group.
# --------------------------------------------------------------------------


def test_the_location_bucket_survives_the_trim():
    """The most expensive thing the overflow used to cost. The city group was
    appended near the end, so it fell off every long query — which is why
    results could come back geographically wrong while the query on screen
    plainly named the city."""
    parsed = jd_parser._heuristic_parse(ML_JD)
    tier1 = parsed.xray_queries
    assert tier1
    assert all("Bangalore" in q or "Bengaluru" in q for q in tier1)


def test_the_job_board_negative_survives_the_trim():
    """Without ``-intitle:"jobs"`` an X-Ray search returns LinkedIn *job
    listings* rather than candidate profiles, and every one of those costs a
    profile fetch downstream before anyone notices it is not a person."""
    parsed = jd_parser._heuristic_parse(ML_JD)
    assert all('-intitle:"jobs"' in q for q in parsed.xray_queries)


def test_a_fourth_skill_group_is_dropped_before_the_location():
    """The explicit trade. Requiring a match from four separate skill clusters
    is a precision setting nobody asked for; requiring the right city is the
    job. When both cannot fit, the fourth group goes."""
    parsed = jd_parser._heuristic_parse(ML_JD)
    precision_query = parsed.xray_queries[0]
    and_clauses = precision_query.count(" AND ")
    assert and_clauses < 5  # title + 4 skill groups + location would be 5
    assert "Bangalore" in precision_query


def test_the_title_group_is_never_dropped_entirely():
    """Trimming must not turn the precision query into a skills-only search.
    Dropping the title outright would also collide with the deliberately
    title-less variant further down the matrix, paying twice for one search."""
    parsed = jd_parser._heuristic_parse(ML_JD)
    assert "Machine Learning Engineer" in parsed.xray_queries[0]


def test_a_long_title_group_is_narrowed_rather_than_dropped():
    """A 5-variant title group is 25 words on its own. Its variants are all
    names for the same role, so keeping the two closest phrasings costs far
    less than losing the primary skill group."""
    long_titles = [
        "Senior Machine Learning Engineer",
        "Senior ML Engineer",
        "Senior AI Engineer",
        "Senior Artificial Intelligence Engineer",
        "Senior Deep Learning Engineer",
    ]
    head = "(" + " OR ".join(f'"{t}"' for t in long_titles) + ")"
    fitted = jd_parser._fit_to_budget(
        [
            (jd_parser.RANK_HEAD, head),
            (jd_parser.RANK_PRIMARY_SKILLS, "(LLM OR RAG OR LangChain)"),
            (jd_parser.RANK_LOCATION, "(Bangalore OR Bengaluru)"),
        ]
    )
    assert count_query_words(fitted) <= jd_parser.QUERY_BODY_BUDGET
    assert "Senior Machine Learning Engineer" in fitted  # the JD's own title
    assert "(LLM OR RAG OR LangChain)" in fitted  # the skills survived
    assert "Bangalore" in fitted
    assert "Senior Deep Learning Engineer" not in fitted  # narrowed away


def test_a_head_that_alone_exceeds_the_budget_is_still_a_query():
    """Pathological input — a 40-word title. Returning an over-length query is
    better than returning an empty one: the first 32 words still search for the
    right thing, whereas an empty query would be handed to the SERP as a bare
    ``site:linkedin.com/in/`` and return the whole of LinkedIn."""
    head = " ".join(f'"phrase{i} of a very long title"' for i in range(8))
    fitted = jd_parser._fit_to_budget([(jd_parser.RANK_HEAD, head)])
    assert fitted.strip()


def test_narrowing_a_group_to_one_term_drops_the_parentheses():
    assert jd_parser._narrow_or_group("(A OR B OR C)", 1) == "A"
    assert jd_parser._narrow_or_group("(A OR B OR C)", 2) == "(A OR B)"
    assert jd_parser._narrow_or_group("(A OR B OR C)", 9) == "(A OR B OR C)"
    assert jd_parser._narrow_or_group("Engineer", 1) == "Engineer"


def test_a_single_title_variant_needs_no_or_group():
    """``(Engineer OR Engineer)`` was real output: a bare role noun expanded to
    itself plus a leading-space duplicate, so the tightest budget in the module
    paid three words for one term."""
    variants = jd_parser._title_variants("Engineer")
    assert variants == ["Engineer"]
    parsed = ParsedJob(title="Engineer", skills={"backend": ["Python", "FastAPI"]})
    queries = jd_parser._build_boolean_queries(parsed)
    assert all("Engineer OR Engineer" not in q for q in queries)


def test_queries_are_deduped_after_trimming_not_before():
    """E3's cheapest half. Two cores that differ only in a clause the budget
    removes render as the same string, and each one costs a search credit."""
    parsed = jd_parser._heuristic_parse(ML_JD)
    for tier in (parsed.xray_queries, parsed.xray_queries_tier2):
        assert len(tier) == len(set(tier))


# --------------------------------------------------------------------------
# E5: the generic-title crash. Not a degraded search — a job that reported
# itself FAILED with no candidates at all.
# --------------------------------------------------------------------------


@pytest.mark.parametrize("title", ["Engineer", "Developer", "Analyst", "Specialist"])
def test_a_generic_title_with_categorised_skills_does_not_crash(title):
    """``ask_noun`` fell back to ``singles``, which was only assigned inside the
    ``if not or_groups`` branch. A title whose every word is a generic role term
    plus categorised skills present meant that branch was skipped and ``singles``
    was unbound: UnboundLocalError, caught by ``Pipeline.run``, job marked FAILED
    with zero candidates. It read as "sourcing is broken" rather than one
    misplaced assignment."""
    parsed = ParsedJob(
        title=title,
        skills={"backend": ["Python", "FastAPI"], "cloud": ["AWS", "Docker"]},
        exclusions=["intern"],
    )
    queries = jd_parser._build_boolean_queries(parsed)
    assert queries
    for query in queries:
        assert count_query_words(query) <= jd_parser.QUERY_BODY_BUDGET, query


def test_a_generic_title_still_produces_ask_variants():
    """The point of the ask variants is to match bios that describe the work
    when the headline differs. With no distinctive noun in the title, the
    strongest skill stands in — a bare ``"build"`` would match the whole web."""
    parsed = ParsedJob(
        title="Engineer",
        skills={"data_science": ["Machine Learning", "PyTorch"]},
    )
    queries = jd_parser._build_boolean_queries(parsed)
    ask_queries = [q for q in queries if '"build"' in q]
    assert ask_queries
    assert all(q.strip() != '"build"' for q in ask_queries)


def test_a_generic_title_with_no_skills_at_all_still_returns_queries():
    """The emptiest input the parser can hand the builder. Nothing to search on
    but the title itself — which is still a search, and still not a crash."""
    parsed = ParsedJob(title="Engineer")
    queries = jd_parser._build_boolean_queries(parsed)
    assert queries
    assert all(count_query_words(q) <= jd_parser.QUERY_BODY_BUDGET for q in queries)


def test_a_distinctive_title_stays_seniority_and_title_locked():
    """The junk fix. Before, a distinctive title like "Senior Machine Learning
    Engineer" still produced title-less recall queries (bare "Senior AND
    <skills>" and skills-only-plus-location), which matched adjacent-role and
    mid-level profiles — ~60% of the sourced pool was junk. Now every query for
    a distinctive title carries the title OR-group, and no ask-verb variants
    ("build" AND "senior machine learning") are emitted."""
    parsed = ParsedJob(
        title="Senior Machine Learning Engineer",
        seniority="Senior",
        skills={
            "frameworks": ["PyTorch", "TensorFlow"],
            "genai": ["LLM", "RAG", "LangChain"],
            "cloud": ["AWS", "GCP"],
        },
        location_constraints="Bangalore",
        location_strategy=jd_parser._location_strategy("Bangalore"),
        exclusions=["intern", "student"],
    )
    queries = jd_parser._build_boolean_queries(parsed)
    assert queries
    for q in [*queries, *parsed.xray_queries_tier2]:
        assert "Machine Learning Engineer" in q, q  # title never dropped
        assert '"build"' not in q and '"design"' not in q, q  # no ask-verb junk


def test_the_heuristic_parser_survives_a_generic_jd_end_to_end():
    jd = "Engineer wanted. Python, FastAPI, Docker, AWS. Bangalore. 4 years."
    parsed = jd_parser._heuristic_parse(jd)
    assert parsed.xray_queries
    for query in _all_queries(parsed):
        assert count_query_words(query) <= jd_parser.QUERY_BODY_BUDGET, query


# --------------------------------------------------------------------------
# The LLM path. It bypasses the builder entirely, so turning on an API key
# would otherwise reintroduce exactly the truncation this file exists to stop.
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_llm_supplied_queries_are_not_served_verbatim(monkeypatch):
    """The model's hand-written Boolean strings are the source of the sourcing
    junk: query to query the LLM drops the seniority lock ("Machine Learning
    Engineer" with no "Senior"), omits the location bucket, and forgets the
    -intitle:"jobs" guard. So the parser now uses the LLM only for the *fields*
    and always assembles the queries with the deterministic builder, which is
    seniority-locked, location-cascaded and budget-fitted. This pins that the
    model's raw ``boolean_queries`` never reach Google unchanged."""
    overlong = (
        '("Senior Machine Learning Engineer" OR "Senior ML Engineer" OR '
        '"Senior AI Engineer" OR "Senior Artificial Intelligence Engineer") '
        'AND (LLM OR RAG OR LangChain OR "Fine-tuning") '
        'AND (PyTorch OR TensorFlow OR "Deep Learning" OR NLP) '
        "AND (AWS OR Docker OR Kubernetes) "
        "AND (Bangalore OR Bengaluru) "
        '-intern -student -fresher -trainee -intitle:"jobs"'
    )
    assert count_query_words(overlong) > jd_parser.QUERY_WORD_BUDGET  # precondition

    async def fake_chat_json(*_args, **_kwargs):
        return {
            "title": "Senior Machine Learning Engineer",
            "seniority": "Senior",
            "skills": {"data_science": ["LLM", "RAG"]},
            "location_constraints": "Bangalore",
            "keywords": ["LLM", "RAG"],
            "exclusions": ["intern"],
            "boolean_queries": [overlong],
        }

    monkeypatch.setattr(jd_parser, "chat_json", fake_chat_json)
    parsed = await jd_parser.parse_job_description("Senior ML Engineer, Bangalore")
    assert parsed.xray_queries
    # The LLM's verbatim string is not one of the served queries.
    assert overlong not in parsed.xray_queries
    for query in parsed.xray_queries:
        assert count_query_words(query) <= jd_parser.QUERY_BODY_BUDGET, query
        # Every builder query keeps the location bucket and the job-board guard.
        assert "Bangalore" in query or "Bengaluru" in query, query
        assert '-intitle:"jobs"' in query, query


@pytest.mark.asyncio
async def test_the_llm_path_uses_the_builder_and_gets_a_tier_2_cascade(monkeypatch):
    """The builder owns query assembly on the LLM path too. It supplies both a
    seniority/location-aware Tier-1 and the Tier-2 catch-all the LLM never
    returns, so a thin Tier-1 run always has a fallback."""

    async def fake_chat_json(*_args, **_kwargs):
        return {
            "title": "Backend Engineer",
            "skills": {"backend": ["Python", "FastAPI"]},
            "location_constraints": "Bangalore",
            "keywords": ["Python"],
            "exclusions": [],
            "boolean_queries": ['"Backend Engineer" AND Python AND Bangalore'],
        }

    monkeypatch.setattr(jd_parser, "chat_json", fake_chat_json)
    parsed = await jd_parser.parse_job_description("Backend Engineer, Bangalore")
    # Not the LLM's verbatim string — the builder's assembled queries.
    assert parsed.xray_queries
    assert parsed.xray_queries != ['"Backend Engineer" AND Python AND Bangalore']
    assert all("Backend Engineer" in q for q in parsed.xray_queries)
    assert parsed.xray_queries_tier2


def test_fit_external_query_leaves_a_short_query_untouched():
    query = '"Backend Engineer" AND Python AND Bangalore -intitle:"jobs"'
    assert jd_parser.fit_external_query(query) == query


def test_splitting_a_boolean_string_ignores_and_inside_a_group():
    parts = jd_parser._split_top_level(
        '("A B" OR C) AND (D OR "E AND F") -intern -intitle:"jobs"'
    )
    assert parts == ['("A B" OR C)', '(D OR "E AND F")', "-intern", '-intitle:"jobs"']
