import httpx
import pytest
import respx
from httpx import Response

from app.core.config import get_settings
from app.services import fetcher


@pytest.mark.asyncio
async def test_linkedin_urls_route_to_exa(respx_mock):
    """Compliance: LinkedIn URLs must go through Exa, never direct scraping."""
    settings = get_settings()
    respx.post(fetcher.EXA_ENDPOINT).mock(
        return_value=Response(
            200,
            json={"results": [{"text": "Software Engineer at Acme Corp"}]},
        )
    )
    settings.exa_api_key = "test-key"
    result = await fetcher.route_and_fetch_profile("https://linkedin.com/in/johndoe")
    assert result["source"] == "EXA"
    assert "Software Engineer" in result["content"]
    assert result["ok"] is True


@pytest.mark.asyncio
async def test_exa_missing_key_returns_empty(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "exa_api_key", None)
    result = await fetcher.fetch_via_exa("https://linkedin.com/in/johndoe")
    assert result["content"] == ""
    assert result["source"] == "EXA"
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_non_linkedin_urls_route_to_crawl4ai(monkeypatch):
    """External URLs must go through Crawl4AI path (Crawl4AI not installed)."""
    settings = get_settings()
    monkeypatch.setattr(settings, "exa_api_key", None)

    async def fake_camoufox(url):
        return {
            "source": "CAMOUFOX_STEALTH",
            "content": "portfolio content",
            "url": url,
            "ok": True,
        }

    monkeypatch.setattr(fetcher, "fetch_via_camoufox_fallback", fake_camoufox)

    result = await fetcher.route_and_fetch_profile("https://johndoe.dev")
    assert result["source"] == "CAMOUFOX_STEALTH"


# --------------------------------------------------------------------------
# The `ok` contract (B3). Every failure path has to be distinguishable from a
# successful fetch of a genuinely blank page, because the caller spends real
# money on whatever comes back and writes it to the database permanently.
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_exa_network_error_is_a_failed_fetch_not_a_crash(respx_mock, monkeypatch):
    """A dropped connection used to raise and kill the whole run mid-way,
    losing every candidate still queued behind this one."""
    monkeypatch.setattr(get_settings(), "exa_api_key", "test-key")
    respx_mock.post(fetcher.EXA_ENDPOINT).mock(
        side_effect=httpx.ConnectError("connection reset")
    )
    result = await fetcher.fetch_via_exa("https://linkedin.com/in/johndoe")
    assert result["ok"] is False
    assert result["content"] == ""


@pytest.mark.asyncio
async def test_exa_non_200_is_a_failed_fetch(respx_mock, monkeypatch):
    monkeypatch.setattr(get_settings(), "exa_api_key", "test-key")
    respx_mock.post(fetcher.EXA_ENDPOINT).mock(return_value=Response(429))
    result = await fetcher.fetch_via_exa("https://linkedin.com/in/johndoe")
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_exa_non_json_body_is_a_failed_fetch(respx_mock, monkeypatch):
    monkeypatch.setattr(get_settings(), "exa_api_key", "test-key")
    respx_mock.post(fetcher.EXA_ENDPOINT).mock(
        return_value=Response(200, text="<html>rate limited</html>")
    )
    result = await fetcher.fetch_via_exa("https://linkedin.com/in/johndoe")
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_exa_no_results_is_a_failed_fetch(respx_mock, monkeypatch):
    """Exa answered but has nothing for this profile — not a blank person."""
    monkeypatch.setattr(get_settings(), "exa_api_key", "test-key")
    respx_mock.post(fetcher.EXA_ENDPOINT).mock(
        return_value=Response(200, json={"results": []})
    )
    result = await fetcher.fetch_via_exa("https://linkedin.com/in/johndoe")
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_exa_whitespace_only_text_is_a_failed_fetch(respx_mock, monkeypatch):
    monkeypatch.setattr(get_settings(), "exa_api_key", "test-key")
    respx_mock.post(fetcher.EXA_ENDPOINT).mock(
        return_value=Response(200, json={"results": [{"text": "   \n  "}]})
    )
    result = await fetcher.fetch_via_exa("https://linkedin.com/in/johndoe")
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_camoufox_unavailable_reports_unfetched(monkeypatch):
    """Camoufox is not installed in the test environment, so the import raises —
    which is the same shape as the browser failing on a live machine."""
    result = await fetcher.fetch_via_camoufox_fallback("https://johndoe.dev")
    assert result["ok"] is False
    assert result["source"] == "UNFETCHED"
    assert result["url"] == "https://johndoe.dev"


# --------------------------------------------------------------------------
# A3 — text already in hand is not fetched again.
#
# Exa's `/search` returns page contents with the results for the same credit, so
# a LinkedIn profile discovered through Exa arrives with its text attached. The
# router called `/contents` for that same URL anyway: two billed calls to read
# one person once, on the primary discovery path for every run.
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_prefetched_text_skips_the_paid_fetch(respx_mock, monkeypatch):
    """No HTTP mock is registered here on purpose: respx fails any unmocked
    request, so this test would error rather than pass if the router still called
    Exa.
    """
    monkeypatch.setattr(get_settings(), "exa_api_key", "test-key")
    record = {
        "url": "https://linkedin.com/in/janedoe",
        "full_text": "Jane Doe\nBackend Engineer at Acme\nPython, FastAPI",
        "text_source": "EXA_SEARCH",
    }

    result = await fetcher.route_and_fetch_profile(record["url"], record)

    assert result["ok"] is True
    assert result["source"] == "EXA_SEARCH"
    assert "FastAPI" in result["content"]
    assert respx_mock.calls.call_count == 0


@pytest.mark.asyncio
async def test_a_record_without_text_still_fetches(respx_mock, monkeypatch):
    monkeypatch.setattr(get_settings(), "exa_api_key", "test-key")
    respx_mock.post(fetcher.EXA_ENDPOINT).mock(
        return_value=Response(200, json={"results": [{"text": "fetched profile"}]})
    )
    result = await fetcher.route_and_fetch_profile(
        "https://linkedin.com/in/janedoe", {"url": "https://linkedin.com/in/janedoe"}
    )
    assert result["content"] == "fetched profile"
    assert result["source"] == "EXA"
    assert respx_mock.calls.call_count == 1


@pytest.mark.asyncio
async def test_blank_prefetched_text_is_not_treated_as_content(respx_mock, monkeypatch):
    """A whitespace-only `full_text` must fall through to a real fetch rather
    than short-circuit into a candidate built from nothing — the E7 failure.
    """
    monkeypatch.setattr(get_settings(), "exa_api_key", "test-key")
    respx_mock.post(fetcher.EXA_ENDPOINT).mock(
        return_value=Response(200, json={"results": [{"text": "real profile text"}]})
    )
    result = await fetcher.route_and_fetch_profile(
        "https://linkedin.com/in/janedoe",
        {"url": "https://linkedin.com/in/janedoe", "full_text": "   \n "},
    )
    assert result["content"] == "real profile text"


@pytest.mark.asyncio
async def test_the_record_argument_is_optional(respx_mock, monkeypatch):
    """Called positionally with one argument all over the codebase and in older
    tests; the signature change must not break any of them.
    """
    monkeypatch.setattr(get_settings(), "exa_api_key", "test-key")
    respx_mock.post(fetcher.EXA_ENDPOINT).mock(
        return_value=Response(200, json={"results": [{"text": "profile"}]})
    )
    result = await fetcher.route_and_fetch_profile("https://linkedin.com/in/janedoe")
    assert result["ok"] is True
