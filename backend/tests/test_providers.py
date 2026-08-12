"""Tests for the provider federation (quota + verification routing)."""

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
    for attr in ALL_KEYS:
        setattr(s, attr, None)
    yield


def _set_keys(**kw):
    from app.core.config import get_settings

    s = get_settings()
    for attr in ALL_KEYS:
        setattr(s, attr, None)
    for attr, val in kw.items():
        setattr(s, attr, val)


def test_quota_summary_shape():
    summary = providers.quota_summary()
    assert set(summary.keys()) == {"PEOPLE", "VERIFY", "SERP"}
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
    expected_payload = {
        "query": 'x "senior ai engineer"',
        "numResults": 10,
        "type": "auto",
        "includeDomains": ["linkedin.com"],
    }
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
        'x "senior ai engineer" AND (pytorch OR llm) -intern (site:linkedin.com/in/)'
    )
    assert len(results) == 1
    assert results[0]["url"] == "https://linkedin.com/in/janedoe"
    assert results[0]["source"] == "LINKEDIN"
    sent = respx.calls.last.request.content.decode()
    assert sent.find("includeDomains") != -1
    assert '"x \\"senior ai engineer\\" pytorch llm"' in sent
    assert sent.find("AND") == -1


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
