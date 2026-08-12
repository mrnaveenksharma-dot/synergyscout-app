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


@pytest.mark.asyncio
async def test_exa_missing_key_returns_empty(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "exa_api_key", None)
    result = await fetcher.fetch_via_exa("https://linkedin.com/in/johndoe")
    assert result["content"] == ""
    assert result["source"] == "EXA"


@pytest.mark.asyncio
async def test_non_linkedin_urls_route_to_crawl4ai(monkeypatch):
    """External URLs must go through Crawl4AI path (Crawl4AI not installed)."""
    settings = get_settings()
    monkeypatch.setattr(settings, "exa_api_key", None)

    async def fake_camoufox(url):
        return {"source": "CAMOUFOX_STEALTH", "content": "portfolio content", "url": url}

    monkeypatch.setattr(fetcher, "fetch_via_camoufox_fallback", fake_camoufox)

    result = await fetcher.route_and_fetch_profile("https://johndoe.dev")
    assert result["source"] == "CAMOUFOX_STEALTH"
