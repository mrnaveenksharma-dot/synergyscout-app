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
) -> list[dict[str, Any]]:
    """Run a single Boolean X-Ray query through the federated SERP layer.

    No key is required: the provider federation tries Exa/Serper/Bright Data
    when configured and otherwise falls back to a free search engine, exactly
    like running the same Boolean string in a browser.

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
    return await serp_search(full, num=num or settings.xray_max_results)


async def run_xray_queries(
    queries: list[str],
    *,
    scope: str = "linkedin",
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Run multiple X-Ray queries and deduplicate the URLs."""
    seen: set[str] = set()
    aggregated: list[dict[str, Any]] = []
    for query in queries[:limit]:
        for result in await xray_search(query, scope=scope):
            if result["url"] in seen:
                continue
            seen.add(result["url"])
            result["query"] = query
            result["scope"] = scope
            aggregated.append(result)
    logger.info("xray[%s]: %d unique URLs from %d queries", scope, len(aggregated), len(queries))
    return aggregated
