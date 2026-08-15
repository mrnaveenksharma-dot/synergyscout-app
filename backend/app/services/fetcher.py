"""Module A: URL Router & Profile Fetcher.

Compliance-critical routing:
- linkedin.com/in/*  ->  Exa API (stateless, no direct scraping)
- other URLs         ->  Crawl4AI async parse
- heavy anti-bot     ->  Camoufox stealth fallback (non-LinkedIn only)

Returns a normalized {"source", "content", "url", "ok"} dict regardless of path.

``ok`` is the important one. Every path here used to report failure as
``{"content": ""}``, which is indistinguishable from a profile that was fetched
successfully and had nothing in it — and the caller could not tell the
difference either, so it spent a contact waterfall, an LLM summary and an
embedding on an empty string and then wrote the result to the database as a
candidate named "Unknown Candidate". ``ok=False`` means "no data came back, do
not build anything from this"; ``ok=True`` with empty content means the fetch
worked and the page really was blank.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.http import client_ctx

logger = logging.getLogger(__name__)
settings = get_settings()

EXA_ENDPOINT = "https://api.exa.ai/contents"


def _failed(source: str, url: str) -> dict[str, Any]:
    """The shape every failure path returns, so callers only check one field."""
    return {"source": source, "content": "", "url": url, "ok": False}


async def route_and_fetch_profile(
    url: str,
    record: dict[str, Any] | None = None,
    crawler: Any | None = None,
) -> dict[str, Any]:
    """Route a URL to the correct fetcher and return {"source", "content", "ok"}.

    ``record`` is the discovery record the URL came from, when there is one. Exa's
    ``/search`` returns the page text alongside the results for the same credit
    (A3), so a LinkedIn profile discovered through Exa already has its content in
    hand by the time it gets here — and this used to call Exa's ``/contents``
    endpoint for the very same profile anyway, paying twice for one person. If the
    text is already there it is used as-is and nothing is billed.

    ``crawler`` is an optional shared Crawl4AI browser opened once for the whole
    run (C2). Opening a headless browser is the single most expensive step in the
    non-LinkedIn path — seconds of startup each time — so a run that crawls a
    dozen open-web profiles used to pay that startup a dozen times. When a shared
    crawler is passed it is reused; when it is ``None`` the old per-call open is
    kept, so nothing breaks when no run-level browser was set up.
    """
    url = url.strip()
    prefetched = (record or {}).get("full_text")
    if isinstance(prefetched, str) and prefetched.strip():
        logger.info(
            "reusing text already returned by %s for %s — no fetch needed",
            (record or {}).get("text_source") or "discovery",
            url,
        )
        return {
            "source": (record or {}).get("text_source") or "EXA_SEARCH",
            "content": prefetched,
            "url": url,
            "ok": True,
        }
    if "linkedin.com/in/" in url:
        return await fetch_via_exa(url)
    return await fetch_via_crawl4ai(url, crawler=crawler)


async def fetch_via_exa(linkedin_url: str) -> dict[str, Any]:
    """Fetch LinkedIn profile text via the Exa API (stateless, allowed)."""
    if not settings.exa_api_key:
        logger.warning("exa_api_key missing — cannot fetch LinkedIn URL %s", linkedin_url)
        return _failed("EXA", linkedin_url)

    headers = {
        "Authorization": f"Bearer {settings.exa_api_key}",
        "Content-Type": "application/json",
    }
    payload = {"ids": [linkedin_url], "text": True}

    try:
        async with client_ctx("exa") as client:
            resp = await client.post(EXA_ENDPOINT, json=payload, headers=headers, timeout=30.0)
    except httpx.HTTPError as exc:
        # A network error was previously an uncaught exception that killed the
        # whole run partway through, losing every candidate still to come.
        logger.warning("exa request failed for %s: %s", linkedin_url, exc)
        return _failed("EXA", linkedin_url)

    if resp.status_code != 200:
        logger.error("exa returned %s for %s", resp.status_code, linkedin_url)
        return _failed("EXA", linkedin_url)
    try:
        data = resp.json()
    except ValueError:
        logger.warning("exa returned a non-JSON body for %s", linkedin_url)
        return _failed("EXA", linkedin_url)

    results = data.get("results") or []
    if not results:
        # Exa answered, but it has no content for this profile. Nothing to build
        # a candidate from, and the run should not pay to process it.
        logger.info("exa has no content for %s", linkedin_url)
        return _failed("EXA", linkedin_url)
    text = results[0].get("text") or ""
    if not text.strip():
        logger.info("exa returned an empty profile for %s", linkedin_url)
        return _failed("EXA", linkedin_url)
    return {"source": "EXA", "content": text, "url": linkedin_url, "ok": True}


async def fetch_via_crawl4ai(
    external_url: str, crawler: Any | None = None
) -> dict[str, Any]:
    """Parse a non-LinkedIn URL asynchronously with Crawl4AI.

    ``crawler`` is a shared, already-open ``AsyncWebCrawler`` when the run set one
    up (C2); it is reused directly and NOT closed here, because the run owns its
    lifetime. When it is ``None`` a throwaway crawler is opened for this one URL,
    which is the original behaviour and the right thing for a one-off call.
    """
    try:
        from crawl4ai import AsyncWebCrawler

        if crawler is not None:
            result = await crawler.arun(url=external_url)
            if result.success and result.markdown:
                return {
                    "source": "CRAWL4AI",
                    "content": result.markdown,
                    "url": external_url,
                    "ok": True,
                }
        else:
            async with AsyncWebCrawler(verbose=False) as own:
                result = await own.arun(url=external_url)
                if result.success and result.markdown:
                    return {
                        "source": "CRAWL4AI",
                        "content": result.markdown,
                        "url": external_url,
                        "ok": True,
                    }
    except Exception as exc:  # pragma: no cover - env dependent
        logger.warning("crawl4ai unavailable/failed (%s) — falling back", exc)
    return await fetch_via_camoufox_fallback(external_url)


@asynccontextmanager
async def open_shared_crawler() -> AsyncIterator[Any | None]:
    """Open one Crawl4AI browser for a whole run, or yield None if unavailable (C2).

    Yields the open crawler when Crawl4AI is installed, so every non-LinkedIn
    fetch in the run reuses one browser instead of starting its own. When the
    library is not installed — as it is not in local dev — this yields ``None``
    and every fetch falls back to its own per-call path exactly as before, so the
    run still works, just without the shared-browser saving.
    """
    try:
        from crawl4ai import AsyncWebCrawler
    except Exception:  # pragma: no cover - env dependent
        yield None
        return
    crawler = AsyncWebCrawler(verbose=False)
    try:
        await crawler.start()
    except Exception as exc:  # pragma: no cover - env dependent
        logger.warning("could not start shared crawler (%s) — per-call fallback", exc)
        yield None
        return
    try:
        yield crawler
    finally:
        try:
            await crawler.close()
        except Exception as exc:  # pragma: no cover - env dependent
            logger.warning("shared crawler close failed: %s", exc)


async def fetch_via_camoufox_fallback(url: str) -> dict[str, Any]:
    """Stealth fallback using local Camoufox anti-detect browser."""
    try:
        from camoufox.async_api import AsyncCamoufox

        async with AsyncCamoufox(headless=True) as browser:
            page = await browser.new_page()
            await page.goto(url, wait_until="domcontentloaded")
            content = await page.content()
            if not (content or "").strip():
                return _failed("CAMOUFOX_STEALTH", url)
            return {
                "source": "CAMOUFOX_STEALTH",
                "content": content,
                "url": url,
                "ok": True,
            }
    except Exception as exc:  # pragma: no cover - env dependent
        logger.error("camoufox failed for %s: %s", url, exc)
        return _failed("UNFETCHED", url)
