"""Step 2B of the pipeline: sourcing candidates from the GitHub API.

Uses GitHub search (users/repos) filtered by skill + location. Never scrapes
profile pages directly — the REST API is the sanctioned interface.
"""

import logging
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.http import client_ctx

logger = logging.getLogger(__name__)
settings = get_settings()

GITHUB_API = "https://api.github.com"
GITHUB_GRAPHQL = "https://api.github.com/graphql"


def _headers() -> dict[str, str]:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if settings.github_token:
        h["Authorization"] = f"Bearer {settings.github_token}"
    return h


async def search_users(query: str) -> list[dict[str, Any]]:
    """Search GitHub users via the search API (needs token for search)."""
    async with client_ctx("github") as client:
        resp = await client.get(
            f"{GITHUB_API}/search/users",
            params={"q": query, "per_page": settings.github_max_results},
            headers=_headers(),
            timeout=20.0,
        )
        if resp.status_code != 200:
            logger.warning("github search returned %s", resp.status_code)
            return []
        return resp.json().get("items", [])


async def fetch_user(username: str) -> dict[str, Any] | None:
    """Fetch a single user's public profile."""
    async with client_ctx("github") as client:
        resp = await client.get(
            f"{GITHUB_API}/users/{username}", headers=_headers(), timeout=20.0
        )
        if resp.status_code != 200:
            return None
        return resp.json()


# A5: the REST route needs one request per user, so a run topping up from GitHub
# spent 20 round trips to turn 20 search hits into 20 usable profiles. GraphQL
# takes them in one, using an aliased field per login inside a single query.
# Capped at 100 per request, which is GitHub's node limit for this shape.
GRAPHQL_BATCH = 100

_USER_FIELDS = """
    login
    name
    bio
    company
    location
    email
    websiteUrl
    url
    avatarUrl
    followers { totalCount }
    repositories(first: 1) { totalCount }
"""


def _graphql_alias(index: int) -> str:
    """GraphQL aliases cannot start with a digit or contain a hyphen, and a login
    can do both, so the position is the alias and the login stays in the argument.
    """
    return f"u{index}"


def _build_batch_query(logins: list[str]) -> str:
    blocks = "\n".join(
        f'{_graphql_alias(i)}: user(login: "{login}") {{{_USER_FIELDS}}}'
        for i, login in enumerate(logins)
        if login
    )
    return f"query {{\n{blocks}\n}}"


def _graphql_to_rest(node: dict[str, Any]) -> dict[str, Any]:
    """Reshape a GraphQL user node into the REST field names.

    Everything downstream — ``normalizer.normalize_candidate``, the talent-pool
    classifier, the stored ``github_meta`` blob — reads REST keys (``html_url``,
    ``blog``, ``public_repos``). Translating here keeps the batching invisible to
    all of it rather than teaching each consumer a second vocabulary.
    """
    return {
        "login": node.get("login"),
        "name": node.get("name"),
        "bio": node.get("bio"),
        "company": node.get("company"),
        "location": node.get("location"),
        "email": node.get("email"),
        "blog": node.get("websiteUrl"),
        "html_url": node.get("url"),
        "avatar_url": node.get("avatarUrl"),
        "followers": (node.get("followers") or {}).get("totalCount"),
        "public_repos": (node.get("repositories") or {}).get("totalCount"),
        "type": "User",
    }


async def fetch_users(logins: list[str]) -> dict[str, dict[str, Any]]:
    """Fetch many profiles at once, keyed by login (A5).

    Returns only the logins that resolved. A missing key means GitHub had nothing
    for that user (renamed, deleted, or a bot), which the caller already handles
    by keeping the thinner search record.

    Falls back to the per-user REST calls when there is no token — GraphQL
    requires authentication, and an unauthenticated run should still work rather
    than silently returning nobody.
    """
    wanted = list(dict.fromkeys(login.strip() for login in logins if login and login.strip()))
    if not wanted:
        return {}

    if not settings.github_token:
        logger.info("no github token — enriching %d users via REST", len(wanted))
        out: dict[str, dict[str, Any]] = {}
        for login in wanted:
            full = await fetch_user(login)
            if full:
                out[login] = full
        return out

    resolved: dict[str, dict[str, Any]] = {}
    async with client_ctx("github") as client:
        for start in range(0, len(wanted), GRAPHQL_BATCH):
            chunk = wanted[start : start + GRAPHQL_BATCH]
            try:
                resp = await client.post(
                    GITHUB_GRAPHQL,
                    json={"query": _build_batch_query(chunk)},
                    headers=_headers(),
                    timeout=30.0,
                )
            except httpx.HTTPError as exc:
                logger.warning("github graphql request failed: %s", exc)
                continue
            if resp.status_code != 200:
                logger.warning("github graphql returned %s", resp.status_code)
                continue
            try:
                body = resp.json()
            except ValueError:
                logger.warning("github graphql returned a non-JSON body")
                continue
            # GraphQL answers 200 with partial data: one bad login puts an entry in
            # `errors` and `null` in its alias while every other user resolves
            # normally. Those are kept, not discarded with the batch.
            for error in body.get("errors") or []:
                logger.info("github graphql: %s", error.get("message"))
            data = body.get("data") or {}
            for i, login in enumerate(chunk):
                node = data.get(_graphql_alias(i))
                if isinstance(node, dict) and node.get("login"):
                    resolved[login] = _graphql_to_rest(node)
    logger.info(
        "github: enriched %d/%d users in %d graphql request(s)",
        len(resolved),
        len(wanted),
        (len(wanted) + GRAPHQL_BATCH - 1) // GRAPHQL_BATCH,
    )
    return resolved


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
