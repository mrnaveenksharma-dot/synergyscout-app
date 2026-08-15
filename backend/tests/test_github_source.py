"""Tests for GitHub sourcing, and for batching the profile enrichment (A5).

The search API returns login and html_url and almost nothing else — no name, no
bio, no company — so every hit needs a second call to become a usable candidate.
That second call was one REST request per user: twenty search hits, twenty round
trips, each with its own TCP handshake and its own slice of the hourly rate limit.

GraphQL takes all twenty in one request by aliasing a `user(login:)` field per
username. The awkward part is the failure mode, and it is what most of this file
is about: GraphQL answers 200 with *partial* data. One deleted account puts an
entry in `errors` and `null` in its alias while every other user resolves
normally. Discarding the batch on any error would throw away nineteen good
profiles because of one bad login.
"""

import json

import pytest
import respx
from httpx import Response

from app.core.config import get_settings
from app.services import github_source


@pytest.fixture(autouse=True)
def _token(monkeypatch):
    """GraphQL requires authentication, so the batch path needs a token."""
    monkeypatch.setattr(get_settings(), "github_token", "gh-test-token")
    yield


def node(login: str, **kw) -> dict:
    """A GraphQL user node as GitHub returns one."""
    base = {
        "login": login,
        "name": login.title(),
        "bio": "Backend engineer",
        "company": "@acme",
        "location": "Bengaluru, India",
        "email": None,
        "websiteUrl": None,
        "url": f"https://github.com/{login}",
        "avatarUrl": None,
        "followers": {"totalCount": 12},
        "repositories": {"totalCount": 34},
    }
    base.update(kw)
    return base


# --------------------------------------------------------------------------
# A5 — one request instead of twenty.
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_many_users_are_fetched_in_one_request(respx_mock):
    logins = [f"dev{i}" for i in range(20)]
    respx.post(github_source.GITHUB_GRAPHQL).mock(
        return_value=Response(
            200,
            json={"data": {f"u{i}": node(login) for i, login in enumerate(logins)}},
        )
    )

    out = await github_source.fetch_users(logins)

    assert respx.calls.call_count == 1, "twenty REST calls collapse into one"
    assert set(out) == set(logins)


@pytest.mark.asyncio
async def test_the_payload_is_rest_shaped(respx_mock):
    """Everything downstream — the normalizer, the talent-pool classifier, the
    stored `github_meta` blob — reads REST field names. Translating here keeps the
    batching invisible to all of it instead of teaching each consumer a second
    vocabulary.
    """
    respx.post(github_source.GITHUB_GRAPHQL).mock(
        return_value=Response(
            200,
            json={
                "data": {
                    "u0": node(
                        "janedoe",
                        name="Jane Doe",
                        websiteUrl="https://jane.dev",
                        url="https://github.com/janedoe",
                    )
                }
            },
        )
    )

    out = await github_source.fetch_users(["janedoe"])

    profile = out["janedoe"]
    assert profile["login"] == "janedoe"
    assert profile["name"] == "Jane Doe"
    assert profile["html_url"] == "https://github.com/janedoe"
    assert profile["blog"] == "https://jane.dev"
    assert profile["public_repos"] == 34
    assert profile["followers"] == 12
    assert profile["type"] == "User", "the discovery loop filters on this"


@pytest.mark.asyncio
async def test_a_login_that_is_not_a_valid_alias_still_works(respx_mock):
    """GraphQL aliases cannot start with a digit or contain a hyphen, and a
    GitHub login can do both. The alias is the position; the login stays in the
    argument.
    """
    respx.post(github_source.GITHUB_GRAPHQL).mock(
        return_value=Response(200, json={"data": {"u0": node("7-eleven-dev")}})
    )

    out = await github_source.fetch_users(["7-eleven-dev"])

    assert "7-eleven-dev" in out
    sent = json.loads(respx.calls.last.request.content.decode())
    assert '"7-eleven-dev"' in sent["query"]


@pytest.mark.asyncio
async def test_duplicate_logins_are_asked_for_once(respx_mock):
    respx.post(github_source.GITHUB_GRAPHQL).mock(
        return_value=Response(200, json={"data": {"u0": node("janedoe")}})
    )
    await github_source.fetch_users(["janedoe", "janedoe", "janedoe"])
    sent = json.loads(respx.calls.last.request.content.decode())
    assert sent["query"].count("user(login:") == 1


@pytest.mark.asyncio
async def test_an_empty_list_makes_no_request(respx_mock):
    assert await github_source.fetch_users([]) == {}
    assert respx.calls.call_count == 0


@pytest.mark.asyncio
async def test_blank_logins_are_dropped(respx_mock):
    assert await github_source.fetch_users([None, "", "  "]) == {}  # type: ignore[list-item]
    assert respx.calls.call_count == 0


@pytest.mark.asyncio
async def test_more_users_than_the_node_limit_are_chunked(respx_mock):
    logins = [f"dev{i}" for i in range(github_source.GRAPHQL_BATCH + 5)]
    respx.post(github_source.GITHUB_GRAPHQL).mock(
        return_value=Response(200, json={"data": {}})
    )
    await github_source.fetch_users(logins)
    assert respx.calls.call_count == 2


# --------------------------------------------------------------------------
# Partial failure — the reason this needs its own tests.
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_one_bad_login_does_not_lose_the_others(respx_mock):
    """A deleted or renamed account is normal in a batch of twenty. GitHub
    answers 200 with that alias null, an entry in `errors`, and every other user
    resolved — so the good ones have to survive.
    """
    respx.post(github_source.GITHUB_GRAPHQL).mock(
        return_value=Response(
            200,
            json={
                "data": {"u0": node("alive"), "u1": None, "u2": node("also-alive")},
                "errors": [{"message": "Could not resolve to a User with the login of 'gone'."}],
            },
        )
    )

    out = await github_source.fetch_users(["alive", "gone", "also-alive"])

    assert set(out) == {"alive", "also-alive"}
    assert "gone" not in out, "absent means the caller keeps the thin search record"


@pytest.mark.asyncio
async def test_a_non_200_returns_nothing_rather_than_raising(respx_mock):
    """The caller falls back to the search record, which still has a login and a
    URL. An exception here would kill the whole run partway through.
    """
    respx.post(github_source.GITHUB_GRAPHQL).mock(return_value=Response(401))
    assert await github_source.fetch_users(["janedoe"]) == {}


@pytest.mark.asyncio
async def test_a_non_json_body_returns_nothing(respx_mock):
    respx.post(github_source.GITHUB_GRAPHQL).mock(
        return_value=Response(200, text="<html>rate limited</html>")
    )
    assert await github_source.fetch_users(["janedoe"]) == {}


@pytest.mark.asyncio
async def test_a_network_error_returns_nothing(respx_mock):
    import httpx

    respx.post(github_source.GITHUB_GRAPHQL).mock(
        side_effect=httpx.ConnectError("no route to host")
    )
    assert await github_source.fetch_users(["janedoe"]) == {}


@pytest.mark.asyncio
async def test_without_a_token_it_falls_back_to_rest(respx_mock, monkeypatch):
    """GraphQL is authenticated-only. An unauthenticated run should still enrich
    its candidates rather than silently return nobody.
    """
    monkeypatch.setattr(get_settings(), "github_token", None)
    respx.get("https://api.github.com/users/janedoe").mock(
        return_value=Response(200, json={"login": "janedoe", "name": "Jane Doe"})
    )

    out = await github_source.fetch_users(["janedoe"])

    assert out["janedoe"]["name"] == "Jane Doe"


# --------------------------------------------------------------------------
# The single-user path stays, as the fallback for anything the batch missed.
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_fetch_user_still_works(respx_mock):
    respx.get("https://api.github.com/users/janedoe").mock(
        return_value=Response(200, json={"login": "janedoe", "bio": "engineer"})
    )
    fetched = await github_source.fetch_user("janedoe")
    assert fetched is not None
    assert fetched["bio"] == "engineer"


@pytest.mark.asyncio
async def test_fetch_user_returns_none_on_404(respx_mock):
    respx.get("https://api.github.com/users/ghost").mock(return_value=Response(404))
    assert await github_source.fetch_user("ghost") is None


@pytest.mark.asyncio
async def test_search_users_returns_items(respx_mock):
    respx.get(url__startswith="https://api.github.com/search/users").mock(
        return_value=Response(200, json={"items": [{"login": "janedoe", "type": "User"}]})
    )
    assert await github_source.search_users("python location:India") == [
        {"login": "janedoe", "type": "User"}
    ]


@pytest.mark.asyncio
async def test_search_users_survives_a_rate_limit(respx_mock):
    respx.get(url__startswith="https://api.github.com/search/users").mock(
        return_value=Response(403)
    )
    assert await github_source.search_users("python") == []


def test_queries_carry_the_location_when_there_is_one():
    queries = github_source.build_github_queries(["Python", "FastAPI"], "Bangalore")
    assert all("location:Bangalore" in q for q in queries)


def test_a_remote_role_gets_no_location_filter():
    queries = github_source.build_github_queries(["Python"], "Remote")
    assert "location:" not in queries[0]
