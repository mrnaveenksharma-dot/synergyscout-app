"""Module A: URL Router & Profile Fetcher.

Compliance-critical routing:
- linkedin.com/in/*  ->  Exa API (stateless, no direct scraping)
- other URLs         ->  Crawl4AI async parse
- heavy anti-bot     ->  Camoufox stealth fallback (non-LinkedIn only)

Returns a normalized {"source", "content"} dict regardless of path.
"""

import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

EXA_ENDPOINT = "https://api.exa.ai/contents"


async def route_and_fetch_profile(url: str) -> dict[str, Any]:
    """Route a URL to the correct fetcher and return {"source", "content"}."""
    url = url.strip()
    if "linkedin.com/in/" in url:
        return await fetch_via_exa(url)
    return await fetch_via_crawl4ai(url)


async def fetch_via_exa(linkedin_url: str) -> dict[str, Any]:
    """Fetch LinkedIn profile text via the Exa API (stateless, allowed)."""
    if not settings.exa_api_key:
        logger.warning("exa_api_key missing — cannot fetch LinkedIn URL %s", linkedin_url)
        return {"source": "EXA", "content": "", "url": linkedin_url}

    headers = {
        "Authorization": f"Bearer {settings.exa_api_key}",
        "Content-Type": "application/json",
    }
    payload = {"ids": [linkedin_url], "text": True}

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(EXA_ENDPOINT, json=payload, headers=headers)
        if resp.status_code != 200:
            logger.error("exa returned %s", resp.status_code)
            return {"source": "EXA", "content": "", "url": linkedin_url}
        data = resp.json()

    results = data.get("results") or []
    text = results[0].get("text", "") if results else ""
    return {"source": "EXA", "content": text, "url": linkedin_url}


async def fetch_via_crawl4ai(external_url: str) -> dict[str, Any]:
    """Parse a non-LinkedIn URL asynchronously with Crawl4AI."""
    try:
        from crawl4ai import AsyncWebCrawler

        async with AsyncWebCrawler(verbose=False) as crawler:
            result = await crawler.arun(url=external_url)
            if result.success and result.markdown:
                return {"source": "CRAWL4AI", "content": result.markdown, "url": external_url}
    except Exception as exc:  # pragma: no cover - env dependent
        logger.warning("crawl4ai unavailable/failed (%s) — falling back", exc)
    return await fetch_via_camoufox_fallback(external_url)


async def fetch_via_camoufox_fallback(url: str) -> dict[str, Any]:
    """Stealth fallback using local Camoufox anti-detect browser."""
    try:
        from camoufox.async_api import AsyncCamoufox

        async with AsyncCamoufox(headless=True) as browser:
            page = await browser.new_page()
            await page.goto(url, wait_until="domcontentloaded")
            content = await page.content()
            return {"source": "CAMOUFOX_STEALTH", "content": content, "url": url}
    except Exception as exc:  # pragma: no cover - env dependent
        logger.error("camoufox failed for %s: %s", url, exc)
        return {"source": "UNFETCHED", "content": "", "url": url}
