"""Spending the money on the right candidates (A1 + B1 + B2 + B4).

Four findings, one mechanism.

**A1.** `xray_max_results` was 10. Serper bills per *request*, not per result,
and accepts up to 100 in one — so 90% of every search credit was being thrown
away. The same five credits that returned ~50 URLs now return ~500. It is one
integer, and it is only safe because of the other three.

**B1.** Every SERP result already carries a `title` and a `snippet`, and for a
LinkedIn result those two fields hold the name, the headline and usually the
location. The pipeline ignored both and went straight to a paid profile fetch for
every URL, then an LLM summary, an embedding and a contact waterfall for each —
and computed the fit score at step 6 of 8, after all of it. The data that decides
relevance was free, discarded, and then bought back.

**B2.** `matches_location` ran on the *fetched* profile: one Exa call, one
waterfall, one summary and one embedding after the point where the snippet had
already said "Seattle, Washington".

**B4.** Nothing capped a run. Whatever discovery returned got the full treatment,
which is how A1's ten-fold volume would have turned a cheap run into an expensive
one.

The mechanism is ordering, not exclusion. Every one of these tests that could be
written as "the bad record is dropped" is deliberately written as "the bad record
goes last" instead — a snippet is a fragment, and E7 already taught this codebase
what happens when a fragment is treated as proof.
"""

import pytest

from app.core.config import Settings
from app.services import prescreen
from app.services.location import countries_in, country_of
from app.services.prescreen import (
    NO_TEXT_SCORE,
    location_conflict,
    needs_paid_fetch,
    prescreen_score,
    prescreen_text,
    shortlist,
)

SKILLS = {
    "backend": ["Python", "FastAPI", "Django"],
    "cloud": ["AWS", "Docker", "Kubernetes"],
}


def serp(url: str, title: str = "", snippet: str = "") -> dict:
    """A discovery record as `run_xray_queries` produces one."""
    return {"url": url, "source": "LINKEDIN", "title": title, "snippet": snippet}


# --------------------------------------------------------------------------
# A1 — the integer, and the guard rails that make it safe.
# --------------------------------------------------------------------------


def test_a_search_request_now_asks_for_a_full_page_of_results():
    """The whole of A1. Serper bills per request; asking for 10 when 100 costs
    the same was throwing away 90% of every credit."""
    assert Settings().xray_max_results >= 100


def test_the_extra_volume_has_a_ceiling_above_it():
    """A1 without B4 is a bill, not a feature."""
    settings = Settings()
    assert settings.max_candidates_per_run > 0
    assert settings.max_paid_fetches_per_run > 0
    # Paid fetches are capped below the candidate ceiling on purpose: people-
    # provider and GitHub records cost nothing from that allowance.
    assert settings.max_paid_fetches_per_run <= settings.max_candidates_per_run


def test_the_prescreen_does_not_silently_filter_by_default():
    """`prescreen_min_score` at 0 means the pre-screen only ever *orders*. A
    default above 0 would turn a truncated snippet into a rejected person."""
    assert Settings().prescreen_min_score == 0.0


# --------------------------------------------------------------------------
# B1 — the free text, and what it is worth.
# --------------------------------------------------------------------------


def test_the_free_serp_fields_are_read_at_all():
    """They were not. `record["snippet"]` was never touched by the pipeline."""
    text = prescreen_text(
        serp(
            "https://linkedin.com/in/asha",
            title="Asha Rao - Senior Backend Engineer - Razorpay",
            snippet="Bengaluru, India. Python, FastAPI, AWS, Kubernetes.",
        )
    )
    assert "Asha Rao" in text
    assert "FastAPI" in text
    assert "Bengaluru" in text


def test_a_structured_record_contributes_its_own_fields():
    """A people-provider record is not a SERP hit — it arrives with a headline
    and a location already parsed, so there is nothing to guess and no fetch to
    save."""
    text = prescreen_text(
        {
            "url": "https://linkedin.com/in/dev",
            "people_record": {
                "full_name": "Dev Patel",
                "headline": "Backend Engineer",
                "location": "Pune, India",
                "raw_bio": "Django and Postgres.",
            },
        }
    )
    assert "Dev Patel" in text
    assert "Django" in text
    assert "Pune" in text


def test_a_github_record_contributes_its_own_fields():
    text = prescreen_text(
        {
            "url": "https://github.com/rk",
            "github_profile": {
                "login": "rk",
                "name": "Ravi K",
                "bio": "Python, Kubernetes",
                "location": "Hyderabad",
            },
        }
    )
    assert "Ravi K" in text
    assert "Kubernetes" in text


def test_a_snippet_naming_the_stack_outscores_one_that_does_not():
    strong = prescreen_score(SKILLS, "Senior Backend Engineer. Python, FastAPI, AWS, Docker.")
    weak = prescreen_score(SKILLS, "Senior Engineer. 500+ connections. See my profile.")
    assert strong > weak


def test_an_empty_snippet_is_marked_unscoreable_rather_than_scored_zero():
    """The distinction matters: zero means "no overlap", unscoreable means "we
    were told nothing". Treating the second as the first would push perfectly
    good candidates to the back of the queue for a SERP's formatting choice."""
    assert prescreen_score(SKILLS, "") == NO_TEXT_SCORE
    assert prescreen_score(SKILLS, "   ") == NO_TEXT_SCORE


def test_a_job_with_no_parsed_skills_scores_everything_neutrally():
    """Nothing to compare against is not the same as a bad match."""
    assert prescreen_score({}, "Some engineer somewhere") == 50.0


def test_only_a_bare_url_costs_a_paid_fetch():
    assert needs_paid_fetch(serp("https://linkedin.com/in/asha")) is True
    assert needs_paid_fetch({"url": "x", "people_record": {"full_name": "A"}}) is False
    assert needs_paid_fetch({"url": "x", "github_profile": {"login": "a"}}) is False


def test_the_strongest_snippet_is_profiled_first():
    """This is where the money moves. The pipeline walks the returned order and
    stops at its ceiling, so position is spend."""
    records = [
        serp("https://linkedin.com/in/weak", snippet="Engineer. 500+ connections."),
        serp("https://linkedin.com/in/strong", snippet="Python FastAPI Django AWS Docker Kubernetes"),
    ]
    result = shortlist(records, SKILLS, None)
    assert result.records[0]["url"].endswith("strong")


def test_free_records_are_profiled_before_paid_ones():
    """A people-provider record needs no fetch at all, so profiling it first
    costs nothing and can only make the run better."""
    records = [
        serp("https://linkedin.com/in/paid", snippet="Python FastAPI AWS Docker"),
        {"url": "https://linkedin.com/in/free", "people_record": {"full_name": "Free", "headline": "x"}},
    ]
    result = shortlist(records, SKILLS, None)
    assert result.records[0]["url"].endswith("free")


def test_the_ordering_is_stable_for_equal_records():
    """Two identical snippets keep their discovery order, so the same search
    twice profiles the same people twice — reproducibility is the difference
    between a bug you can find and one you cannot."""
    records = [serp(f"https://linkedin.com/in/p{i}", snippet="Python") for i in range(5)]
    result = shortlist(records, SKILLS, None)
    assert [r["url"] for r in result.records] == [r["url"] for r in records]


def test_nothing_is_dropped_by_the_prescreen():
    """The load-bearing invariant of this whole module. It reorders; it does not
    decide."""
    records = [
        serp("https://linkedin.com/in/a", snippet="Python FastAPI"),
        serp("https://linkedin.com/in/b", snippet="Seattle, Washington. Go and Rust."),
        serp("https://linkedin.com/in/c"),
    ]
    result = shortlist(records, SKILLS, "Bangalore")
    assert len(result.records) == 3
    assert {r["url"] for r in result.records} == {r["url"] for r in records}


def test_the_score_is_recorded_on_the_record_for_the_run_log():
    records = [serp("https://linkedin.com/in/a", snippet="Python FastAPI AWS")]
    result = shortlist(records, SKILLS, None)
    assert result.records[0]["prescreen_score"] > 0
    assert result.records[0]["prescreen_location_conflict"] is False


def test_the_summary_counts_what_it_moved():
    records = [
        serp("https://linkedin.com/in/a", snippet="Python FastAPI AWS Docker"),
        serp("https://linkedin.com/in/b", snippet="Based in Seattle, Washington. Golang."),
        serp("https://linkedin.com/in/c"),
    ]
    result = shortlist(records, SKILLS, "Bangalore")
    assert result.scored == 2
    assert result.unscoreable == 1
    assert result.location_conflicts == 1
    assert "pointed at another country" in result.summary()


# --------------------------------------------------------------------------
# B2 — the location filter runs before the money, not after.
# --------------------------------------------------------------------------


def test_countries_in_finds_every_country_not_just_the_first():
    """`country_of` stops at the first hit, which is right for a location field
    and wrong for a snippet: a snippet can name a city, a country, an employer's
    head office and a university in one sentence."""
    found = countries_in("Bengaluru, India · previously Seattle, Washington")
    assert found == {"India", "United States"}


def test_the_word_in_is_not_a_country():
    """Found by this file. `"in"` is a real country code and was in the alias
    table in lower case, so *any* sentence containing the preposition resolved to
    India — "Based in Seattle, Washington" included. That made the location check
    quietly useless in both directions: no US profile ever looked like a
    conflict, and no Indian role could be told apart from anywhere else."""
    assert countries_in("Based in Seattle, Washington") == {"United States"}
    assert country_of("Working in Berlin") == "Germany"


def test_the_word_us_is_not_a_country_either():
    """Same class of bug, same fix. "Join us at Acme" is not a location."""
    assert countries_in("Join us at Acme, Berlin") == {"Germany"}


def test_a_capitalised_country_code_still_resolves():
    """The codes are kept rather than deleted, because a location field really
    does arrive as "Bengaluru, IN" — the capitalisation is the whole signal."""
    assert country_of("Bengaluru, IN") == "India"
    assert country_of("Austin, TX, US") == "United States"
    assert "India" in countries_in("Pune, IN · Backend Engineer")


def test_a_snippet_pointing_somewhere_else_is_flagged():
    assert location_conflict("Based in Seattle, Washington. Golang.", "Bangalore") is True


def test_a_snippet_that_also_mentions_the_required_country_is_not_flagged():
    """The case E7 was about, now at the pre-screen layer. A Bangalore engineer
    who did a US master's or lists a US employer must not be demoted for it."""
    assert (
        location_conflict("Bengaluru, India. MS from Carnegie Mellon, Pittsburgh.", "Bangalore")
        is False
    )


def test_a_snippet_naming_no_country_is_not_flagged():
    """No evidence is not evidence against."""
    assert location_conflict("Senior Backend Engineer. 500+ connections.", "Bangalore") is False


def test_no_constraint_means_no_conflict():
    assert location_conflict("Seattle, Washington", None) is False


def test_a_remote_role_does_not_flag_anyone():
    """`country_of("Remote")` is None, so there is no required country to be
    outside of."""
    assert location_conflict("Seattle, Washington", "Remote") is False


def test_a_conflicting_snippet_is_demoted_not_removed():
    records = [
        serp("https://linkedin.com/in/us", snippet="Seattle, Washington. Python FastAPI AWS Docker Kubernetes Django"),
        serp("https://linkedin.com/in/in", snippet="Bengaluru, India. Python"),
    ]
    result = shortlist(records, SKILLS, "Bangalore")
    assert result.records[0]["url"].endswith("in")
    assert result.records[-1]["url"].endswith("us")
    assert len(result.records) == 2


def test_a_structured_record_is_never_demoted_for_its_location():
    """There is no fetch to save on a people-provider record, so demoting it
    buys nothing and the hard `matches_location` check later is the right place
    to make that call — on real data rather than a fragment."""
    records = [
        {
            "url": "https://linkedin.com/in/free",
            "people_record": {"full_name": "A", "location": "Seattle, Washington"},
        },
        serp("https://linkedin.com/in/paid", snippet="Bengaluru, India. Python FastAPI"),
    ]
    result = shortlist(records, SKILLS, "Bangalore")
    assert result.records[0]["url"].endswith("free")
    assert result.location_conflicts == 0


def test_the_location_filter_can_be_turned_off():
    records = [
        serp("https://linkedin.com/in/us", snippet="Seattle, Washington. Python FastAPI AWS Docker"),
        serp("https://linkedin.com/in/in", snippet="Bengaluru, India."),
    ]
    result = shortlist(records, SKILLS, "Bangalore", location_filter=False)
    assert result.location_conflicts == 0
    assert result.records[0]["url"].endswith("us")


# --------------------------------------------------------------------------
# min_score — available, off by default, and still not a filter.
# --------------------------------------------------------------------------


def test_a_min_score_demotes_rather_than_drops():
    records = [
        serp("https://linkedin.com/in/weak", snippet="Engineer. 500+ connections."),
        serp("https://linkedin.com/in/strong", snippet="Python FastAPI AWS"),
    ]
    result = shortlist(records, SKILLS, None, min_score=20.0)
    assert len(result.records) == 2
    assert result.records[-1]["url"].endswith("weak")
    assert result.no_overlap == 1


def test_an_unscoreable_record_is_not_treated_as_a_weak_one():
    """An empty snippet must not be counted against the person. It outranks a
    snippet that was readable and showed nothing."""
    records = [
        serp("https://linkedin.com/in/weak", snippet="Engineer. 500+ connections."),
        serp("https://linkedin.com/in/silent"),
    ]
    result = shortlist(records, SKILLS, None, min_score=20.0)
    assert result.no_overlap == 1
    assert result.records[0]["url"].endswith("silent")


def test_an_empty_discovery_list_is_not_an_error():
    result = shortlist([], SKILLS, "Bangalore")
    assert result.records == []
    assert "0 records" in result.summary()


@pytest.mark.parametrize("constraint", [None, "", "Bangalore", "Remote", "Atlantis"])
def test_shortlisting_is_total_over_constraints(constraint):
    """Whatever the constraint, every record comes back."""
    records = [serp(f"https://linkedin.com/in/p{i}", snippet="Python") for i in range(4)]
    assert len(shortlist(records, SKILLS, constraint).records) == 4


def test_the_module_never_mutates_the_order_of_the_input_list():
    """The pipeline logs `len(urls)` against the original list; silently
    reordering the caller's list would make that log describe something else."""
    records = [
        serp("https://linkedin.com/in/weak", snippet="Engineer."),
        serp("https://linkedin.com/in/strong", snippet="Python FastAPI AWS Docker"),
    ]
    original = [r["url"] for r in records]
    shortlist(records, SKILLS, None)
    assert [r["url"] for r in records] == original


def test_prescreen_is_the_name_the_pipeline_imports():
    """Cheap guard against a rename breaking the wiring silently."""
    assert hasattr(prescreen, "shortlist")
    assert hasattr(prescreen, "needs_paid_fetch")
