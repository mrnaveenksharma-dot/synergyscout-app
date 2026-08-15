"""The pooled httpx client shared per host family (C1).

Every provider call used to open its own client inside an ``async with`` block,
paying a fresh TCP + TLS handshake for every request against a small set of
hosts. These pin the two properties that make the pool both a saving and safe:
the same family hands back the same client, and a client built on a closed loop
is never reused.
"""

import asyncio

import pytest

from app.core import http as http_pool


@pytest.fixture(autouse=True)
async def _clear_pool():
    await http_pool.aclose_all()
    yield
    await http_pool.aclose_all()


async def test_same_family_returns_the_same_client():
    a = http_pool.get_client("exa")
    b = http_pool.get_client("exa")
    assert a is b


async def test_different_families_get_different_clients():
    exa = http_pool.get_client("exa")
    github = http_pool.get_client("github")
    assert exa is not github


async def test_a_closed_client_is_rebuilt():
    first = http_pool.get_client("verify")
    await first.aclose()
    second = http_pool.get_client("verify")
    assert second is not first
    assert not second.is_closed


def test_a_client_from_another_loop_is_not_reused():
    """A client built on one event loop must never be handed out on another —
    that is exactly the 'Event loop is closed' failure the loop key prevents.

    Deliberately a *sync* test so it owns loop creation: it spins up two separate
    loops and shows the pool hands each its own client.
    """

    holder: dict[str, object] = {}

    async def grab() -> object:
        return http_pool.get_client("serp")

    loop_one = asyncio.new_event_loop()
    try:
        holder["a"] = loop_one.run_until_complete(grab())
    finally:
        loop_one.close()

    loop_two = asyncio.new_event_loop()
    try:
        holder["b"] = loop_two.run_until_complete(grab())
    finally:
        loop_two.close()

    assert holder["a"] is not holder["b"]


async def test_aclose_all_empties_the_pool():
    http_pool.get_client("people")
    http_pool.get_client("github")
    await http_pool.aclose_all()
    assert http_pool._clients == {}


async def test_client_ctx_does_not_close_on_exit():
    async with http_pool.client_ctx("exa") as client:
        pass
    assert not client.is_closed
    # And the pool still holds it, so the next call reuses it.
    assert http_pool.get_client("exa") is client
