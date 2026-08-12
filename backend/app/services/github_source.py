"""Step 2B of the pipeline: sourcing candidates from the GitHub API.

Uses GitHub search (users/repos) filtered by skill + location. Never scrapes
profile pages directly — the REST API is the sanctioned interface.
"""

import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

GITHUB_API = "https://api.github.com"


def _headers() -> dict[str, str]:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if settings.github_token:
        h["Authorization"] = f"Bearer {settings.github_token}"
    return h


async def search_users(query: str) -> list[dict[str, Any]]:
    """Search GitHub users via the search API (needs token for search)."""
    async with httpx.AsyncClient(timeout=20.0, headers=_headers()) as client:
        resp = await client.get(
            f"{GITHUB_API}/search/users",
            params={"q": query, "per_page": settings.github_max_results},
        )
        if resp.status_code != 200:
            logger.warning("github search returned %s", resp.status_code)
            return []
        return resp.json().get("items", [])


async def fetch_user(username: str) -> dict[str, Any] | None:
    """Fetch a single user's public profile."""
    async with httpx.AsyncClient(timeout=20.0, headers=_headers()) as client:
        resp = await client.get(f"{GITHUB_API}/users/{username}")
        if resp.status_code != 200:
            return None
        return resp.json()


def build_github_queries(skills: list[str], location: str | None) -> list[str]:
    """Construct GitHub search queries from parsed skills."""
    base = ["language:Python", "language:TypeScript", "language:Go", "language:Java"]
    queries: list[str] = []
    for skill in skills[:4]:
        q = skill
        if location and location.lower() not in ("remote", "hybrid"):
            q += f" location:{location}"
        queries.append(q)
    if not queries:
        queries = base
    return queries
