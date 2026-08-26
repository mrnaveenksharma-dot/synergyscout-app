"""Step 2A of the pipeline: stateless Boolean X-Ray search.

Serper.dev is the primary SERP; the provider federation (providers.py) falls
back to Bright Data when Serper's free quota is consumed. Returns public
profile URLs (LinkedIn, GitHub, personal sites). No scraping of any page
happens here — this only returns URLs to feed the profile fetcher.

Two scopes, driven by the LinkedIn-first sourcing strategy:
- LinkedIn-scoped: queries narrowed with ``site:linkedin.com/in/`` (primary).
- Open-web: general ``site:`` mix used only as a fallback when LinkedIn
  yields too few candidates.
"""

import logging
from typing import Any

from app.core.config import get_settings
from app.core.urls import canonical_url
from app.services.providers import serp_search

logger = logging.getLogger(__name__)
settings = get_settings()

# LinkedIn-inclusive X-Ray queries are only allowed because the profile
# content is later fetched via the Exa API — never scraped directly.
LINKEDIN_SUFFIX = "site:linkedin.com/in/"
OPEN_WEB_SUFFIX = (
    "site:linkedin.com/in/ OR site:github.com OR site:behance.net OR site:medium.com"
)


def _is_linkedin_url(url: str) -> bool:
    return "linkedin.com/in/" in url


async def xray_search(
    query: str,
    *,
    num: int | None = None,
    scope: str = "linkedin",
    paid: bool = False,
) -> list[dict[str, Any]]:
    """Run a single Boolean X-Ray query through the federated SERP layer.

    No key is required: the free pass (``paid=False``, the default) runs the
    Boolean string through a free search engine, exactly like running it in a
    browser. The escalation pass (``paid=True``) is used by the pipeline only
    when the free pass comes up short, and lets the federation reach for the
    configured paid providers (Serper/Exa/Bright Data).

    The ``site:`` operator is placed FIRST, as a prefix — Google/Serper
    honours ``site:linkedin.com/in/ (...)`` but silently drops results when
    the site: clause is wrapped in parentheses at the tail of the query.
    """
    if "site:" in query:
        full = query  # already carries its own scope operator
    elif scope == "linkedin":
        full = f"{LINKEDIN_SUFFIX} ({query})"
    else:
        full = f"({OPEN_WEB_SUFFIX}) ({query})"
    return await serp_search(full, num=num or settings.xray_max_results, paid=paid)


async def run_xray_queries(
    queries: list[str],
    *,
    scope: str = "linkedin",
    limit: int = 5,
    paid: bool = False,
) -> list[dict[str, Any]]:
    """Run multiple X-Ray queries and deduplicate the URLs.

    Deduping happens on the canonical URL, not the raw string: the same profile
    comes back from two queries as `/in/jane-doe` and `/in/jane-doe/`, and every
    duplicate that survives this loop costs a profile fetch further down.

    Per-query yield is logged (A2). The builder generates eight queries in a
    deliberate order — the precision query first, the recall bets last — and this
    used to run the first five and silently discard the rest. It took the *first*
    five rather than the best five, and there was no way to tell the difference
    because nothing recorded what any individual query returned. `new` (URLs this
    query contributed that no earlier query had) is the number that matters: a
    query returning 40 results of which 0 are new is a paid request that bought
    nothing, and that is the signal 4.8's adaptive budget will need.
    """
    seen: set[str] = set()
    aggregated: list[dict[str, Any]] = []
    for position, query in enumerate(queries[:limit], start=1):
        results = await xray_search(query, scope=scope, paid=paid)
        new = 0
        for result in results:
            canonical = canonical_url(result.get("url"))
            if not canonical or canonical in seen:
                continue
            seen.add(canonical)
            result["url"] = canonical
            result["query"] = query
            result["query_position"] = position
            result["scope"] = scope
            aggregated.append(result)
            new += 1
        logger.info(
            "xray[%s] query %d/%d: %d results, %d new — %s",
            scope,
            position,
            min(len(queries), limit),
            len(results),
            new,
            query[:120],
        )
    logger.info(
        "xray[%s]: %d unique URLs from %d of %d queries",
        scope,
        len(aggregated),
        min(len(queries), limit),
        len(queries),
    )
    return aggregated
