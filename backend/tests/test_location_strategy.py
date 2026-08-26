"""Unlisted cities, positive country markers, and no duplicate searches.

Three findings, one file, because they are the same story from three angles: the
query builder was asking Google narrower questions than we thought, and quietly
excluding real candidates while doing it.

**E6 — unlisted cities lost the safety net.** ``_location_strategy`` only knew 16
cities. Anything else — Ahmedabad, Jaipur, Coimbatore, Kochi, most of the world —
came back with ``country_context: None`` and ``allow_no_location_fallback:
False``, so there was no Tier-2 cascade at all and the single Tier-1 query
demanded that literal city string on the profile. A Kochi engineer whose LinkedIn
location field reads "Kerala, India" was invisible, and nothing in the run said
so.

**E7 — the Tier-2 negatives excluded the people we wanted.** Tier-2 dropped the
city and instead negated nine other countries. But ``-"United States"`` fires on
a Bangalore engineer who did a US master's, lists a US employer, or writes
"distributed teams across the United States" — none of which is evidence about
where they live. It also spent ~11 words of a 32-word budget to do it. Asking for
India directly is the same question, better answered, in a third of the words.

**E3/E4 — eight slots, fewer than eight searches.** Every slot is a paid SERP
call. Cores 2-5 are the same title group AND-ed with one skill group each, and
once the budget trimmed them several came out byte-identical: the same search,
billed repeatedly. Meanwhile the ask-verb variants were generated at the end of
the matrix and never reached a SERP, because the structured cores had already
taken all eight slots.
"""

import pytest

from app.services import jd_parser
from app.services.jd_parser import ParsedJob, count_query_words

# An unlisted city (not one of the 16 in CITY_LOCATIONS) with enough skills that
# the budget has to make real choices.
KOCHI_JD = """Senior Backend Engineer
We need 6+ years of production backend work. Python, FastAPI, Django,
PostgreSQL, Redis, AWS, Docker, Kubernetes, Kafka, Terraform.
Location: Kochi, Kerala.
No interns, students or freshers.
"""


def _all_queries(parsed: ParsedJob) -> list[str]:
    return [*parsed.xray_queries, *parsed.xray_queries_tier2]


# --------------------------------------------------------------------------
# E6 — an unlisted city still gets placed on the map.
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("location", "country"),
    [
        ("Ahmedabad", "India"),
        ("Jaipur", "India"),
        ("Coimbatore", "India"),
        ("Kochi", "India"),
        ("Indore", "India"),
        ("Nagpur", "India"),
        ("Chandigarh", "India"),
        ("Surat", "India"),
        # Outside India too — the hint map is not India-only.
        ("Manchester", "United Kingdom"),
        ("Rotterdam", "Netherlands"),
        ("Denver", "United States"),
        ("Brisbane", "Australia"),
    ],
)
def test_an_unlisted_city_resolves_to_its_country(location, country):
    """This is the whole of E6: before, every one of these returned
    ``country_context: None``, which meant no Tier-2 cascade at all."""
    strategy = jd_parser._location_strategy(location)
    assert strategy["country_context"] == country
    assert strategy["allow_no_location_fallback"] is True
    assert strategy["target_cities"] == [location]


def test_an_unlisted_city_gets_a_real_tier_2_cascade():
    """The consequence that mattered. A Kochi JD used to produce one Tier-1
    query demanding the literal string "Kochi, Kerala" and an empty Tier-2 — so
    a thin run had nowhere to widen to and the job just came back short."""
    parsed = jd_parser._heuristic_parse(KOCHI_JD)
    assert parsed.location_strategy["country_context"] == "India"
    assert parsed.xray_queries_tier2, "an unlisted city must still get a fallback"


def test_a_city_named_with_its_state_still_resolves():
    """JDs write "Kochi, Kerala" and "Ahmedabad (Hybrid)", not bare city names.
    Exact-match lookup missed all of them."""
    for written in ("Kochi, Kerala", "Kochi, Kerala, India", "Ahmedabad (Hybrid)"):
        assert jd_parser._location_strategy(written)["country_context"] == "India"


def test_a_listed_city_is_not_shadowed_by_the_hint_map():
    """The 16 known cities keep their alias expansion — the hint map is a
    fallback, not a replacement. "Bangalore" must still bring "Bengaluru" with
    it, because half of LinkedIn writes one and half the other."""
    strategy = jd_parser._location_strategy("Bangalore")
    cities = [c.lower() for c in strategy["target_cities"]]
    assert "bengaluru" in cities
    assert strategy["country_context"] == "India"


def test_a_longer_city_name_wins_over_a_substring():
    """"Navi Mumbai" and "Greater Noida" both contain a shorter city. Matching
    shortest-first would resolve them to the wrong place; both happen to be in
    India, so the test is about the rule, not the answer."""
    assert jd_parser._country_for_city("navi mumbai") == "India"
    assert jd_parser._country_for_city("greater noida") == "India"


def test_a_city_name_is_matched_on_word_boundaries():
    """Substring matching would place "Goalpara" in Goa and "Punetown" in Pune."""
    assert jd_parser._country_for_city("goalpara") is None
    assert jd_parser._country_for_city("goa") == "India"


def test_a_bare_country_resolves_and_keeps_its_fallback():
    """A JD that says only "India" has no city to search on, but the country is
    known, so Tier-2 still has something to work with. This used to return
    ``allow_no_location_fallback: False`` — the one case where there genuinely
    is no city to drop, and so the one case where a fallback costs nothing."""
    strategy = jd_parser._location_strategy("India")
    assert strategy["country_context"] == "India"
    assert strategy["allow_no_location_fallback"] is True


def test_a_genuinely_unknown_location_is_still_searched_literally():
    """Not every string is a place. "Atlantis" gets searched as written and gets
    no fallback, because there is nothing honest to widen to."""
    strategy = jd_parser._location_strategy("Atlantis")
    assert strategy["country_context"] is None
    assert strategy["allow_no_location_fallback"] is False
    assert strategy["target_cities"] == ["Atlantis"]


@pytest.mark.parametrize("word", ["Remote", "remote", "Hybrid", "hybrid"])
def test_remote_and_hybrid_are_not_places(word):
    strategy = jd_parser._location_strategy(word)
    assert strategy["target_cities"] == []
    assert strategy["country_context"] is None


def test_the_heuristic_parser_finds_an_unlisted_city_in_the_jd_body():
    """``_heuristic_parse`` scans the JD text for a location. It only looked for
    the 16 listed cities and then for country names, so a JD naming Coimbatore
    and no country came out with no location at all."""
    parsed = jd_parser._heuristic_parse(
        "Backend Engineer\n5+ years Python and PostgreSQL. Based in Coimbatore.\n"
    )
    assert parsed.location_constraints
    assert parsed.location_strategy["country_context"] == "India"


def test_a_city_in_the_headline_does_not_end_up_inside_the_title():
    """"Senior ML Engineer — Ahmedabad, Gujarat" is an ordinary headline. The
    em dash was not a clause separator, so the city rode into the title and
    reached Google as a quoted phrase no profile contains — five wasted words
    of the tightest budget in the module, on every query."""
    parsed = jd_parser._heuristic_parse(
        "Senior Machine Learning Engineer — Ahmedabad, Gujarat\n"
        "6+ years. Python, PyTorch, TensorFlow, AWS, Docker.\n"
    )
    assert parsed.title == "Senior Machine Learning Engineer"
    assert "Gujarat" not in " ".join(parsed.xray_queries)


# --------------------------------------------------------------------------
# E7 — Tier-2 asks where someone is, instead of denying eight other places.
# --------------------------------------------------------------------------


def test_tier_2_asks_for_the_country_positively():
    parsed = jd_parser._heuristic_parse(KOCHI_JD)
    assert parsed.xray_queries_tier2
    for query in parsed.xray_queries_tier2:
        assert "India" in query, query


def test_tier_2_no_longer_negates_other_countries():
    """The regression guard for E7. ``-"United States"`` excluded a Bangalore
    engineer with a US master's or a US employer on their profile."""
    parsed = jd_parser._heuristic_parse(KOCHI_JD)
    for query in parsed.xray_queries_tier2:
        assert '-"United States"' not in query, query
        assert "-Germany" not in query, query
        assert '-"United Kingdom"' not in query, query


def test_the_country_group_is_capped_so_skills_still_fit():
    """India has 8 markers in the map. All 8 would be 15 words of a 31-word
    budget once the ORs are counted — before a single skill is named, and the
    skill groups are what make the query a search rather than a census. The cap
    keeps it under what the nine negatives used to cost (~11 words)."""
    group = jd_parser._country_positive_group("India")
    assert count_query_words(group) < 11
    assert "India" in group
    assert len(jd_parser._or_terms(group)) <= 4


def test_the_country_group_is_matched_case_insensitively():
    """``country_context`` comes from three different code paths; two of them
    title-case it and one does not."""
    assert jd_parser._country_positive_group("united states")
    assert jd_parser._country_positive_group("United States")


def test_an_unmapped_country_yields_no_group_rather_than_a_broken_one():
    assert jd_parser._country_positive_group("Nowhere") == ""


def test_tier_2_still_carries_real_criteria_after_the_country_group():
    """The point of spending fewer words on location is that the words go
    somewhere better. Every Tier-2 query should still name a skill or a title."""
    parsed = jd_parser._heuristic_parse(KOCHI_JD)
    for query in parsed.xray_queries_tier2:
        stripped = query.replace(jd_parser._country_positive_group("India"), "")
        assert any(t in stripped.lower() for t in ("engineer", "python", "aws", "backend")), query


def test_the_budget_invariant_survives_the_positive_country_group():
    """E1's contract, re-asserted against the E6/E7 code paths."""
    for jd in (KOCHI_JD,):
        parsed = jd_parser._heuristic_parse(jd)
        queries = _all_queries(parsed)
        assert queries
        for query in queries:
            assert count_query_words(query) <= jd_parser.QUERY_BODY_BUDGET, query


@pytest.mark.parametrize(
    "location",
    ["Ahmedabad", "Kochi, Kerala", "Bangalore", "India", "Manchester", "Remote", "Atlantis"],
)
def test_the_budget_holds_for_every_kind_of_location(location):
    parsed = ParsedJob(
        title="Senior Backend Engineer",
        seniority="Senior",
        skills={
            "backend": ["Python", "FastAPI", "Django"],
            "data": ["PostgreSQL", "Redis", "Kafka"],
            "cloud": ["AWS", "Docker", "Kubernetes"],
            "tooling": ["Terraform", "Airflow", "Grafana"],
        },
        location_constraints=location,
        location_strategy=jd_parser._location_strategy(location),
        exclusions=["intern", "student", "fresher"],
    )
    queries = jd_parser._build_boolean_queries(parsed)
    for query in [*queries, *parsed.xray_queries_tier2]:
        assert count_query_words(query) <= jd_parser.QUERY_BODY_BUDGET, query


# --------------------------------------------------------------------------
# E3 / E4 — eight paid slots hold eight different searches.
# --------------------------------------------------------------------------


def test_no_two_queries_in_a_tier_are_identical():
    """Each slot is a paid SERP call. Before the fitted-string dedupe, cores
    that differed only in a clause the budget removed produced byte-identical
    queries — the same search, billed twice."""
    parsed = jd_parser._heuristic_parse(KOCHI_JD)
    assert len(set(parsed.xray_queries)) == len(parsed.xray_queries)
    assert len(set(parsed.xray_queries_tier2)) == len(parsed.xray_queries_tier2)


def test_the_ask_variants_reach_a_tier_for_a_generic_title():
    """E4. The ask-verb cores were generated last, so with three or more skill
    groups the structured cores filled all eight slots and the ask variants were
    computed and thrown away. Now they hold reserved slots — but only for a
    generic title, where the title cannot carry the query on its own. (For a
    distinctive title the ask variants are actively harmful and are suppressed;
    see ``test_a_distinctive_title_gets_no_ask_variants``.)"""
    parsed = ParsedJob(
        title="Engineer",
        skills={
            "backend": ["Python", "FastAPI", "Django"],
            "data": ["PostgreSQL", "Redis", "Kafka"],
            "cloud": ["AWS", "Docker", "Kubernetes"],
        },
        location_constraints="Kochi",
        location_strategy=jd_parser._location_strategy("Kochi"),
    )
    queries = jd_parser._build_boolean_queries(parsed)
    verbs = jd_parser.ASK_VERBS[:4]
    assert any(
        any(f'"{verb}"' in query for verb in verbs) for query in queries
    ), queries


def test_a_distinctive_title_gets_no_ask_variants():
    """The junk fix. ``"build" AND "senior backend"`` matches any profile that
    happens to contain both fragments — no seniority lock, no skill filter, no
    role noun. For a title that already names the role, the ask variants only
    add noise, so they are suppressed and every query stays title-scoped."""
    parsed = jd_parser._heuristic_parse(KOCHI_JD)
    for query in jd_parser._build_boolean_queries(parsed):
        assert not any(
            f'"{verb}"' in query for verb in jd_parser.ASK_VERBS[:4]
        ), query
        assert "Backend Engineer" in query, query


def test_the_reservation_does_not_leave_slots_empty():
    """Reserving slots for ask variants must not cost us queries. For a generic
    title — where the ask variants exist — the builder must still fill all eight
    Tier-1 slots, with the reserved-but-unused fallback picking up any slack."""
    parsed = ParsedJob(
        title="Engineer",
        skills={
            "backend": ["Python", "FastAPI", "Django"],
            "data": ["PostgreSQL", "Redis", "Kafka"],
            "cloud": ["AWS", "Docker", "Kubernetes"],
        },
        location_constraints="Bangalore",
        location_strategy=jd_parser._location_strategy("Bangalore"),
    )
    queries = jd_parser._build_boolean_queries(parsed)
    assert len(queries) == jd_parser.TIER1_QUERY_LIMIT


def test_neither_tier_exceeds_its_paid_slot_limit():
    parsed = jd_parser._heuristic_parse(KOCHI_JD)
    assert len(parsed.xray_queries) <= jd_parser.TIER1_QUERY_LIMIT
    assert len(parsed.xray_queries_tier2) <= jd_parser.TIER2_QUERY_LIMIT


def test_the_structured_precision_query_is_still_first():
    """Ordering matters: the pipeline runs queries in order and stops when it
    has enough. Reserving slots for the recall bet must not demote the
    precision query to second place."""
    parsed = jd_parser._heuristic_parse(KOCHI_JD)
    first = parsed.xray_queries[0]
    assert "Backend Engineer" in first
    assert not any(f'"{verb}"' in first for verb in jd_parser.ASK_VERBS[:4])
