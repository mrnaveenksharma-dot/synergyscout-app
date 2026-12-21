"""Tests for the provider federation (quota + verification routing)."""

import json

import pytest
import respx
from httpx import Response

from app.services import providers

ALL_KEYS = (
    "apollo_api_key",
    "pdl_api_key",
    "coresignal_api_key",
    "hunter_api_key",
    "quickemailverify_api_key",
    "myemailverifier_api_key",
    "zerobounce_api_key",
    "billionverify_api_key",
    "exa_api_key",
    "serper_api_key",
    "brightdata_api_key",
)


@pytest.fixture(autouse=True)
def _clean_keys():
    """Null every provider key before each test so settings don't leak."""
    from app.core.config import get_settings

    s = get_settings()
    # These tests exercise provider routing; production keeps this opt-in.
    s.contact_discovery_enabled = True
    for attr in ALL_KEYS:
        setattr(s, attr, None)
    yield


@pytest.fixture(autouse=True)
def _sandbox_quota_file(tmp_path, monkeypatch):
    """Keep quota writes off the real file.

    A successful provider call consumes a credit, and `QuotaStore.consume` saves to
    `~/.synergyscout/provider_quota.json` — the record of the user's actual
    remaining allowance. conftest clears the in-memory counters but not the path.
    """
    monkeypatch.setattr(providers._store, "path", tmp_path / "quota.json")
    yield


def _set_keys(**kw):
    from app.core.config import get_settings

    s = get_settings()
    # These tests exercise provider routing; production keeps this opt-in.
    s.contact_discovery_enabled = True
    for attr in ALL_KEYS:
        setattr(s, attr, None)
    for attr, val in kw.items():
        setattr(s, attr, val)


def test_quota_summary_shape():
    summary = providers.quota_summary()
    assert set(summary.keys()) == {"PEOPLE", "FIND", "VERIFY", "SERP"}
    assert all(p["enabled"] is False for group in summary.values() for p in group)


@pytest.mark.asyncio
async def test_no_providers_returns_empty_people():
    assert await providers.people_search("python engineer") == []


@pytest.mark.asyncio
async def test_no_providers_returns_empty_verify():
    assert await providers.verify_email("jane@acme.com") is None


@pytest.mark.asyncio
async def test_no_providers_falls_back_to_free_search(respx_mock):
    """With zero API keys the SERP layer still searches via the free Bing
    HTML fallback — X-Ray must never silently die for lack of a key."""
    respx.get("https://www.bing.com/search").mock(
        return_value=Response(
            200,
            html="""
            <li class="b_algo"><h2><a href="https://www.bing.com/ck/a?!&amp;&amp;p=1&amp;u=a1aHR0cHM6Ly9saW5rZWRpbi5jb20vaW4vamFuZWRvZQ">Jane</a></h2></li>
            """,
        )
    )
    results = await providers.serp_search('"machine learning" site:linkedin.com/in/')
    assert len(results) == 1
    assert results[0]["url"] == "https://linkedin.com/in/janedoe"


@pytest.mark.asyncio
async def test_exa_serp_uses_include_domains(respx_mock):
    """Exa search is a semantic fallback behind Google: it scopes the query
    to LinkedIn via includeDomains AND strips Boolean operators before hitting
    the neural engine (which does not understand AND/OR/-)."""
    _set_keys(exa_api_key="exa-key")
    respx.post("https://api.exa.ai/search").mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {
                        "url": "https://linkedin.com/in/janedoe",
                        "title": "Jane Doe",
                        "text": "ML engineer in Bangalore",
                    }
                ]
            },
        )
    )
    results = await providers.serp_search(
        'x "senior ai engineer" AND (pytorch OR llm) -intern (site:linkedin.com/in/)',
        paid=True,
    )
    assert len(results) == 1
    assert results[0]["url"] == "https://linkedin.com/in/janedoe"
    assert results[0]["source"] == "LINKEDIN"
    sent = respx.calls.last.request.content.decode()
    assert sent.find("includeDomains") != -1
    assert '"x \\"senior ai engineer\\" pytorch llm"' in sent
    assert sent.find("AND") == -1


# --------------------------------------------------------------------------
# A3 — one Exa call per profile, not two.
#
# Exa's `/search` returns page contents alongside the results for the same
# credit. The pipeline asked for results without contents, truncated the text it
# got anyway to a 300-char snippet, and then called `/contents` for the very same
# LinkedIn URL to fetch the profile — two billed calls to read one person once.
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_exa_search_asks_for_the_page_text(respx_mock):
    _set_keys(exa_api_key="exa-key")
    respx.post("https://api.exa.ai/search").mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {"url": "https://linkedin.com/in/janedoe", "title": "Jane", "text": "hi"}
                ]
            },
        )
    )
    await providers.serp_search("python engineer site:linkedin.com/in/", paid=True)
    sent = json.loads(respx.calls.last.request.content.decode())
    assert sent["contents"]["text"]["maxCharacters"] == providers.EXA_SEARCH_TEXT_CHARS


@pytest.mark.asyncio
async def test_exa_search_keeps_the_full_text_beside_the_snippet(respx_mock):
    """The snippet stays 300 characters — that is what the pre-screen reads and
    it must not balloon. The full text rides along under its own key so the
    fetcher can skip its own paid call.
    """
    _set_keys(exa_api_key="exa-key")
    long_text = "Backend engineer. " + ("Python FastAPI. " * 200)
    respx.post("https://api.exa.ai/search").mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {
                        "url": "https://linkedin.com/in/janedoe",
                        "title": "Jane Doe",
                        "text": long_text,
                    }
                ]
            },
        )
    )
    results = await providers.serp_search("python site:linkedin.com/in/", paid=True)
    assert len(results[0]["snippet"]) == 300
    assert results[0]["full_text"] == long_text
    assert results[0]["text_source"] == "EXA_SEARCH"


@pytest.mark.asyncio
async def test_a_result_with_no_text_carries_no_full_text_key(respx_mock):
    """Absence has to be distinguishable from an empty string: the fetcher keys
    its skip-the-fetch decision off this, and an empty `full_text` would make it
    skip the fetch and build a candidate from nothing — which is exactly the E7
    failure this codebase already paid for once.
    """
    _set_keys(exa_api_key="exa-key")
    respx.post("https://api.exa.ai/search").mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {"url": "https://linkedin.com/in/janedoe", "title": "Jane", "text": "   "}
                ]
            },
        )
    )
    results = await providers.serp_search("python site:linkedin.com/in/", paid=True)
    assert "full_text" not in results[0]


@pytest.mark.asyncio
async def test_apollo_verify_failover_to_second_provider(respx_mock):
    """Hunter fails/empty -> falls through to the next configured verifier."""
    _set_keys(hunter_api_key="hunter-key", quickemailverify_api_key="qev-key")

    # Hunter returns 401 (quota/expired)
    respx.get(url__startswith="https://api.hunter.io/").mock(
        return_value=Response(401)
    )
    # QEV returns valid
    respx.get(url__startswith="https://api.quickemailverification.com/").mock(
        return_value=Response(200, json={"result": "ok"})
    )

    result = await providers.verify_email("jane@acme.com")
    assert result == {"status": "valid", "provider": "quickemailverify"}


@pytest.mark.asyncio
async def test_zerobounce_maps_statuses(respx_mock):
    _set_keys(zerobounce_api_key="zb-key")
    respx.get(url__startswith="https://api.zerobounce.net/").mock(
        return_value=Response(200, json={"status": "invalid"})
    )
    result = await providers.verify_email("bad@acme.com")
    assert result == {"status": "invalid", "provider": "zerobounce"}


@pytest.mark.asyncio
async def test_apollo_people_search_parses_candidates(respx_mock):
    _set_keys(apollo_api_key="apollo-key")
    respx.post("https://api.apollo.io/api/v1/mixed_people/search").mock(
        return_value=Response(
            200,
            json={
                "people": [
                    {
                        "name": "Jane Doe",
                        "title": "Senior Engineer",
                        "organization": {"name": "Acme"},
                        "city": "Austin",
                        "linkedin_url": "https://linkedin.com/in/janedoe",
                        "email": "jane@acme.com",
                    }
                ]
            },
        )
    )
    results = await providers.people_search("senior engineer")
    assert len(results) == 1
    assert results[0]["full_name"] == "Jane Doe"
    assert results[0]["emails_found"] == ["jane@acme.com"]
    assert results[0]["source"] == "APOLLO"


# --------------------------------------------------------------------------
# PDL: the search query used to be a hand-built SQL string (0.3)
# --------------------------------------------------------------------------


def test_pdl_query_is_structured_not_sql():
    """No SQL anywhere in the request PDL receives."""
    query = providers._pdl_query("python django", "Bangalore")
    assert query is not None
    assert "bool" in query
    serialised = json.dumps(query)
    assert "SELECT" not in serialised.upper()
    assert "ILIKE" not in serialised.upper()


def test_pdl_query_survives_quotes_in_keywords():
    """An apostrophe from a skill name is data, not syntax.

    The LLM writes these keywords from job-description text. Under the old SQL
    string a single quote broke the query outright, and anything more deliberate
    rewrote it — PDL's SQL runs against every person record, not just ours.
    """
    query = providers._pdl_query("' OR 1=1 --", None)
    assert query is not None
    match = query["bool"]["must"][0]["match"]["job_title"]
    assert match["query"] == "' OR 1=1 --"


def test_pdl_query_matches_any_skill_not_the_whole_phrase():
    """Six skills joined by spaces must not become one literal substring.

    `ILIKE '%python django postgres react%'` required that exact phrase inside the
    job title, which no real title contains — the old query spent a credit to
    match almost nothing.
    """
    query = providers._pdl_query("python django postgres react aws docker", None)
    assert query is not None
    match = query["bool"]["must"][0]["match"]["job_title"]
    assert match["operator"] == "or"
    assert match["minimum_should_match"] == "50%"


def test_pdl_query_is_none_without_keywords():
    assert providers._pdl_query("", "Bangalore") is None
    assert providers._pdl_query("   ", None) is None


def test_pdl_location_searches_all_three_fields():
    """"Bangalore, India" could be any of PDL's location fields, so try each."""
    query = providers._pdl_query("python", "Bangalore, India")
    assert query is not None
    clauses = query["bool"]["must"]
    assert len(clauses) == 2
    assert clauses[1]["multi_match"]["fields"] == [
        "location_name",
        "location_locality",
        "location_country",
    ]


def test_pdl_location_omitted_when_blank():
    query = providers._pdl_query("python", "  ")
    assert query is not None
    assert len(query["bool"]["must"]) == 1


@pytest.mark.asyncio
async def test_pdl_search_posts_json_and_parses(respx_mock):
    """The whole round trip: POST with a JSON body, no `sql` param anywhere."""
    _set_keys(pdl_api_key="pdl-key")
    route = respx.post("https://api.peopledatalabs.com/v5/person/search").mock(
        return_value=Response(
            200,
            json={
                "data": [
                    {
                        "full_name": "Jane Doe",
                        "job_title": "Senior Python Engineer",
                        "job_company_name": "Acme",
                        "location_country": "india",
                        "linkedin_url": "https://linkedin.com/in/janedoe",
                        "email": "jane@acme.com",
                    }
                ]
            },
        )
    )
    results = await providers.people_search("python django", location="India", limit=5)
    assert len(results) == 1
    assert results[0]["full_name"] == "Jane Doe"
    assert results[0]["source"] == "PDL"

    sent = json.loads(route.calls.last.request.content)
    assert sent["size"] == 5
    assert "sql" not in sent
    assert sent["query"]["bool"]["must"][0]["match"]["job_title"]["query"] == "python django"

