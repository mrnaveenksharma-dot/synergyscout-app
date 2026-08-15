"""A pooled httpx client, shared per host family (C1).

Every provider call used to open its own ``httpx.AsyncClient`` inside an
``async with`` block, which means a fresh TCP connection and a fresh TLS
handshake for *every single request*. A pipeline run makes dozens of calls to a
small set of hosts — Exa, GitHub, Hunter, the people providers, the free search
fallback — so that handshake cost was paid over and over against a host a
connection was already open to. Now that candidates are enriched in concurrent
waves, several of those calls also land on the same host at the same moment.

This module keeps one pooled client per host family and hands it out. Two
details make it safe:

* Clients are keyed by the *running event loop* as well as the family. A client
  built on one test's loop is never reused on another test's closed loop, which
  is where "Event loop is closed" errors come from. Within a single running
  server or run, the loop is stable, so the pool is reused.
* Callers never close the client — it lives for the life of the loop. The
  connection pool is the whole point; closing after each call would defeat it.
  ``aclose_all`` is provided for a clean shutdown hook, not for per-call use.

Per-request timeouts still work: pass ``timeout=`` to ``client.get``/``post``
and it overrides the client default for that one call, so the old per-call
timeout values are preserved at their call sites.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx

# A generous default; individual calls override it per request where they need
# something tighter or looser, exactly as the standalone clients did.
_DEFAULT_TIMEOUT = httpx.Timeout(30.0)

# Connection-pool limits sized for a run's fan-out without letting a burst of
# concurrent waves open an unbounded number of sockets to one host.
_LIMITS = httpx.Limits(max_connections=32, max_keepalive_connections=16)

# Keyed by (event loop id, family). The loop id guards against reuse across a
# closed loop; the family lets callers that want distinct default headers or
# redirect behaviour keep separate pools.
_clients: dict[tuple[int, str], httpx.AsyncClient] = {}


def get_client(
    family: str = "default",
    *,
    headers: dict[str, str] | None = None,
    follow_redirects: bool = False,
) -> httpx.AsyncClient:
    """Return the pooled client for ``family`` on the current event loop.

    ``headers`` and ``follow_redirects`` are applied only when the client is
    first created for a family; later calls reuse the existing client and ignore
    them (per-request headers should be passed to the request itself). This keeps
    the pool stable while still letting the free-search fallback, which needs a
    browser User-Agent and redirect following, have its own configured client.
    """
    loop_id = id(asyncio.get_running_loop())
    key = (loop_id, family)
    client = _clients.get(key)
    if client is None or client.is_closed:
        client = httpx.AsyncClient(
            timeout=_DEFAULT_TIMEOUT,
            limits=_LIMITS,
            headers=headers,
            follow_redirects=follow_redirects,
        )
        _clients[key] = client
    return client


async def aclose_all() -> None:
    """Close every pooled client. For a shutdown hook, not per-call cleanup."""
    for client in list(_clients.values()):
        if not client.is_closed:
            await client.aclose()
    _clients.clear()


@asynccontextmanager
async def client_ctx(
    family: str = "default",
    *,
    headers: dict[str, str] | None = None,
    follow_redirects: bool = False,
) -> AsyncIterator[httpx.AsyncClient]:
    """``async with`` sugar over :func:`get_client` that does NOT close on exit.

    Lets a call site keep its familiar ``async with client_ctx(...) as client:``
    shape while sharing the pooled connection. The client outlives the block on
    purpose — closing it would throw away the keep-alive pool this module exists
    to provide.
    """
    yield get_client(family, headers=headers, follow_redirects=follow_redirects)

