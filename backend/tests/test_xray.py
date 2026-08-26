"""Tests for the X-Ray query runner (A2).

Nothing covered `xray.py` directly before this file, which is how a run could
pay for eight Boolean queries and execute five without anybody noticing. The
parser is *instructed* to produce exactly eight, and each one is a real LLM
output token; `run_xray_queries` sliced `queries[:5]` and dropped the rest.

Worse than the waste: it took the first five, not the best five. The builder
emits them in a deliberate order — the tight precision query first, the loose
recall bets last — so the discarded three were exactly the ones that reach the
candidates the precise query cannot see. And there was no way to notice, because
nothing recorded what any individual query returned; the only log line reported
`len(queries)`, a number that stayed at 8 whether 8 ran or 5 did.

So these tests pin two things: every query the settings allow actually runs, and
per-query yield is logged. The second is not cosmetic — E8 (gate the Tier-2
cascade on scored yield instead of raw count) and 4.8's adaptive budget both need
to know which queries earn their request, and that data has to exist first.
"""

import pytest

from app.core.config import get_settings
from app.services import xray


def result(url: str, title: str = "", snippet: str = "") -> dict:
    """One SERP hit in the shape `serp_search` returns."""
    return {"url": url, "title": title, "snippet": snippet, "source": "LINKEDIN"}


@pytest.fixture
def searches(monkeypatch) -> dict[str, list[str]]:
    """Record every query that reaches the SERP layer, return one hit each.

    The hit is unique per query, so `aggregated` length equals the number of
    queries that actually ran — which is the whole question A2 asks.
    """
    seen: list[str] = []

    async def fake_search(query, *, scope="linkedin", paid=False):
        seen.append(query)
        return [result(f"https://linkedin.com/in/person-{len(seen)}")]

    monkeypatch.setattr(xray, "xray_search", fake_search)
    return {"queries": seen}


# --------------------------------------------------------------------------
# A2 — run every query that was paid for.
# --------------------------------------------------------------------------


async def test_every_query_within_the_limit_runs(searches):
    queries = [f"query {i}" for i in range(8)]
    await xray.run_xray_queries(queries, limit=8)
    assert searches["queries"] == queries


async def test_the_default_settings_now_allow_all_eight(searches):
    """The parser's system prompt asks for "exactly 8 precise Boolean X-Ray
    queries" and the LLM is billed for all 8. At a limit of 5, three were
    generated, paid for and thrown away on every single run.
    """
    assert get_settings().linkedin_xray_queries >= 8


async def test_the_limit_is_still_a_limit(searches):
    """Raising the default is not the same as removing the ceiling: the open-web
    fallback deliberately runs fewer, and a runaway query list must not be able
    to spend an unbounded number of SERP credits.
    """
    await xray.run_xray_queries([f"query {i}" for i in range(8)], limit=3)
    assert len(searches["queries"]) == 3


async def test_fewer_queries_than_the_limit_is_not_an_error(searches):
    await xray.run_xray_queries(["only one"], limit=8)
    assert searches["queries"] == ["only one"]


async def test_an_empty_query_list_makes_no_requests(searches):
    assert await xray.run_xray_queries([], limit=8) == []
    assert searches["queries"] == []


# --------------------------------------------------------------------------
# A2 — per-query yield, the data E8 and 4.8 need.
# --------------------------------------------------------------------------


async def test_each_query_reports_its_own_yield(searches, caplog):
    caplog.set_level("INFO", logger="app.services.xray")
    await xray.run_xray_queries(["alpha", "beta"], limit=8)
    text = caplog.text
    assert "query 1/2" in text
    assert "query 2/2" in text


async def test_a_query_that_found_only_duplicates_reports_zero_new(monkeypatch, caplog):
    """The number that matters. A query returning 40 results of which 0 are new
    is a paid request that bought nothing, and it is indistinguishable from a
    productive one if only the total is logged.
    """
    async def same_person(query, *, scope="linkedin", paid=False):
        return [result("https://linkedin.com/in/jane-doe")]

    monkeypatch.setattr(xray, "xray_search", same_person)
    caplog.set_level("INFO", logger="app.services.xray")

    out = await xray.run_xray_queries(["first", "second"], limit=8)

    assert len(out) == 1, "the same profile is one candidate, not two"
    assert "1 results, 1 new" in caplog.text
    assert "1 results, 0 new" in caplog.text


async def test_the_summary_line_says_how_many_queries_actually_ran(searches, caplog):
    """The old line read "%d unique URLs from %d queries" using `len(queries)`,
    so it said "from 8 queries" while running 5.
    """
    caplog.set_level("INFO", logger="app.services.xray")
    await xray.run_xray_queries([f"q{i}" for i in range(8)], limit=3)
    assert "from 3 of 8 queries" in caplog.text


async def test_each_record_carries_the_query_that_found_it(searches):
    out = await xray.run_xray_queries(["alpha", "beta"], limit=8)
    assert [r["query"] for r in out] == ["alpha", "beta"]
    assert [r["query_position"] for r in out] == [1, 2]


async def test_the_scope_is_recorded_on_every_record(searches):
    out = await xray.run_xray_queries(["alpha"], scope="open", limit=8)
    assert out[0]["scope"] == "open"


# --------------------------------------------------------------------------
# Dedupe, which is what makes the extra volume safe to ask for.
# --------------------------------------------------------------------------


async def test_url_shapes_of_one_profile_collapse_to_one_record(monkeypatch):
    """Four shapes of the same profile arrive across eight queries. Each
    survivor costs a profile fetch downstream, so this is a money question.
    """
    shapes = [
        "https://www.linkedin.com/in/jane-doe/",
        "https://linkedin.com/in/jane-doe",
        "https://in.linkedin.com/in/jane-doe?originalSubdomain=in",
        "https://linkedin.com/in/jane-doe/",
    ]
    calls = {"n": 0}

    async def fake_search(query, *, scope="linkedin", paid=False):
        idx = calls["n"]
        calls["n"] += 1
        return [result(shapes[idx])]

    monkeypatch.setattr(xray, "xray_search", fake_search)
    out = await xray.run_xray_queries(["a", "b", "c", "d"], limit=8)
    assert len(out) == 1


async def test_a_result_with_no_url_is_skipped_not_stored(monkeypatch):
    async def fake_search(query, *, scope="linkedin", paid=False):
        return [{"url": None, "title": "no link"}, result("https://linkedin.com/in/ok")]

    monkeypatch.setattr(xray, "xray_search", fake_search)
    out = await xray.run_xray_queries(["a"], limit=8)
    assert [r["url"] for r in out] == ["https://linkedin.com/in/ok"]


async def test_the_free_serp_fields_survive_the_runner(monkeypatch):
    """The pre-screen reads `title` and `snippet` to decide what gets profiled
    first, so the runner losing them would silently undo B1.
    """
    async def fake_search(query, *, scope="linkedin", paid=False):
        return [
            result(
                "https://linkedin.com/in/jane-doe",
                title="Jane Doe - Backend Engineer",
                snippet="Python, FastAPI, Bengaluru",
            )
        ]

    monkeypatch.setattr(xray, "xray_search", fake_search)
    out = await xray.run_xray_queries(["a"], limit=8)
    assert out[0]["title"] == "Jane Doe - Backend Engineer"
    assert "FastAPI" in out[0]["snippet"]
