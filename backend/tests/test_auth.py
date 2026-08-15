"""The API must be closed by default.

The point of these tests is not that login works — it is that *every* route
refuses an anonymous caller. The previous state of the repo mounted eight routers
with no auth at all, including `DELETE /jobs/{id}` and the `PUT /settings` call
that writes provider API keys, while docker-compose published port 8000 on
0.0.0.0. So the coverage that matters is the sweep at the bottom of this file,
which walks the live OpenAPI schema: a new endpoint added later is tested the
moment it is mounted, without anyone remembering to add a case here.
"""

from __future__ import annotations

import asyncio
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import NullPool

from app.api.deps import get_db
from app.core import auth as auth_module
from app.core.config import get_settings
from app.core.runtime_settings import set_overlay
from app.core.security import (
    SESSION_COOKIE,
    hash_password,
    issue_session_token,
    session_expiry,
    verify_password,
)
from app.main import app
from tests.db import create_test_database, sibling_dsn

PASSWORD = "correct-horse-battery"
PREFIX = get_settings().api_v1_prefix


@pytest.fixture(scope="session")
def api_dsn(test_dsn) -> str:
    """A database of this suite's own, with the real schema.

    Separate from the shared `db_session` database because TestClient drives the
    app on its own event loop in a worker thread: a session created on the
    pytest-asyncio loop cannot be used from there (asyncpg ties futures to the
    loop that created them). So these tests use real connections opened inside
    the app's loop, which means real commits — hence a database nothing else
    reads, and a truncate between tests.
    """
    dsn = sibling_dsn(test_dsn, "api")

    async def setup() -> None:
        from sqlalchemy.ext.asyncio import create_async_engine

        from app.models import Base

        await create_test_database(dsn)
        engine = create_async_engine(dsn, poolclass=NullPool)
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
                await conn.run_sync(Base.metadata.create_all)
        finally:
            await engine.dispose()

    asyncio.run(setup())
    return dsn


@pytest.fixture
def client(api_dsn):
    """A TestClient on a clean database, starting unclaimed.

    `NullPool` matters: every request opens and closes its own connection, so no
    connection outlives the event loop that created it.
    """
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    engine = create_async_engine(api_dsn, poolclass=NullPool)
    sessionmaker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def _override_db():
        async with sessionmaker() as session:
            yield session

    async def _truncate() -> None:
        from sqlalchemy import text

        async with engine.begin() as conn:
            await conn.execute(text("TRUNCATE app_settings"))

    app.dependency_overrides[get_db] = _override_db
    asyncio.run(_truncate())
    set_overlay({})
    auth_module.api_rate_limiter.reset()
    auth_module.login_rate_limiter.reset()
    try:
        # No lifespan: it would load the real database's overlay over the top of
        # whatever a test has just set.
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)
        asyncio.run(_truncate())
        asyncio.run(engine.dispose())
        set_overlay({})
        auth_module.api_rate_limiter.reset()
        auth_module.login_rate_limiter.reset()


@pytest.fixture
def configured_client(client):
    """A client with a password set, but not signed in."""
    set_overlay({"auth_password_hash": hash_password(PASSWORD)})
    client.cookies.clear()
    return client


def _sign_in(client) -> None:
    res = client.post(f"{PREFIX}/auth/login", json={"password": PASSWORD})
    assert res.status_code == 200, res.text


# ---- password hashing ----


def test_hash_is_salted_and_verifies():
    a = hash_password(PASSWORD)
    b = hash_password(PASSWORD)
    assert a != b, "each hash must use a fresh salt"
    assert verify_password(PASSWORD, a)
    assert verify_password(PASSWORD, b)
    assert not verify_password("wrong", a)


def test_hash_does_not_contain_the_password():
    assert PASSWORD not in hash_password(PASSWORD)


def test_verify_returns_false_on_a_corrupt_hash():
    """A damaged setting should lock the account, not crash every request."""
    for broken in ["", "not-a-hash", "scrypt$$$$", "bcrypt$1$2$3$4$5"]:
        assert verify_password(PASSWORD, broken) is False


# ---- session tokens ----


def test_token_round_trips_and_rejects_tampering():
    h = hash_password(PASSWORD)
    token = issue_session_token(h, ttl_seconds=60)
    assert session_expiry(token, h) is not None

    version, expires, signature = token.split(".")
    forged = f"{version}.{int(expires) + 86400}.{signature}"
    assert session_expiry(forged, h) is None, "expiry must be covered by the signature"


def test_token_is_invalid_once_expired():
    h = hash_password(PASSWORD)
    assert session_expiry(issue_session_token(h, ttl_seconds=-1), h) is None


def test_changing_the_password_invalidates_old_tokens():
    old = hash_password(PASSWORD)
    token = issue_session_token(old, ttl_seconds=3600)
    new = hash_password("a-different-password")
    assert session_expiry(token, old) is not None
    assert session_expiry(token, new) is None


def test_token_signed_with_a_different_hash_is_rejected():
    assert session_expiry(issue_session_token(hash_password("a"), 60), hash_password("b")) is None


# ---- setup, login, logout ----


def test_unclaimed_api_rejects_everything_and_says_setup_is_needed(client):
    res = client.get(f"{PREFIX}/jobs")
    assert res.status_code == 401
    assert res.headers.get("X-Synergyscout-Setup-Required") == "1"


def test_status_reports_the_unclaimed_state(client):
    body = client.get(f"{PREFIX}/auth/status").json()
    assert body["configured"] is False
    assert body["authenticated"] is False
    assert body["can_setup"] is True


def test_setup_then_access(client):
    res = client.post(f"{PREFIX}/auth/setup", json={"password": PASSWORD})
    assert res.status_code == 201
    assert SESSION_COOKIE in res.cookies
    assert client.get(f"{PREFIX}/auth/status").json()["authenticated"] is True


def test_setup_rejects_a_short_password(client):
    res = client.post(f"{PREFIX}/auth/setup", json={"password": "short"})
    assert res.status_code == 422


def test_setup_cannot_be_run_twice(configured_client):
    res = configured_client.post(f"{PREFIX}/auth/setup", json={"password": "another-password-x"})
    assert res.status_code == 409


def test_login_with_the_wrong_password_is_rejected(configured_client):
    res = configured_client.post(f"{PREFIX}/auth/login", json={"password": "nope-nope-nope"})
    assert res.status_code == 401
    assert SESSION_COOKIE not in res.cookies


def test_login_grants_access_and_logout_revokes_it(configured_client):
    assert configured_client.get(f"{PREFIX}/settings").status_code == 401
    _sign_in(configured_client)
    assert configured_client.get(f"{PREFIX}/settings").status_code == 200
    configured_client.post(f"{PREFIX}/auth/logout")
    assert configured_client.get(f"{PREFIX}/settings").status_code == 401


def test_session_cookie_is_httponly_and_samesite(configured_client):
    res = configured_client.post(f"{PREFIX}/auth/login", json={"password": PASSWORD})
    header = res.headers["set-cookie"].lower()
    assert "httponly" in header, "a readable cookie can be stolen by any XSS"
    assert "samesite=lax" in header


def test_bearer_token_is_accepted_for_non_browser_clients(configured_client):
    token = configured_client.post(f"{PREFIX}/auth/login", json={"password": PASSWORD}).json()[
        "token"
    ]
    configured_client.cookies.clear()
    res = configured_client.get(f"{PREFIX}/settings", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200


def test_a_forged_cookie_is_rejected(configured_client):
    configured_client.cookies.set(SESSION_COOKIE, f"v1.{int(time.time()) + 9999}.deadbeef")
    assert configured_client.get(f"{PREFIX}/settings").status_code == 401


def test_expired_cookie_is_rejected(configured_client):
    password_hash = auth_module.current_password_hash()
    assert password_hash is not None  # the fixture has already set a password
    expired = issue_session_token(password_hash, ttl_seconds=-1)
    configured_client.cookies.set(SESSION_COOKIE, expired)
    assert configured_client.get(f"{PREFIX}/settings").status_code == 401


# ---- change password ----


def test_change_password_requires_the_current_one(configured_client):
    _sign_in(configured_client)
    res = configured_client.post(
        f"{PREFIX}/auth/change-password",
        json={"current_password": "wrong-one-here", "new_password": "brand-new-password"},
    )
    assert res.status_code == 401


def test_change_password_logs_out_other_sessions(configured_client):
    """Old cookies must stop working — that is the point of re-keying."""
    old_token = configured_client.post(f"{PREFIX}/auth/login", json={"password": PASSWORD}).json()[
        "token"
    ]
    res = configured_client.post(
        f"{PREFIX}/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "brand-new-password"},
    )
    assert res.status_code == 200

    configured_client.cookies.clear()
    stale = configured_client.get(
        f"{PREFIX}/settings", headers={"Authorization": f"Bearer {old_token}"}
    )
    assert stale.status_code == 401
    assert (
        configured_client.post(f"{PREFIX}/auth/login", json={"password": "brand-new-password"}).status_code
        == 200
    )


def test_change_password_rejects_reusing_the_same_one(configured_client):
    _sign_in(configured_client)
    res = configured_client.post(
        f"{PREFIX}/auth/change-password",
        json={"current_password": PASSWORD, "new_password": PASSWORD},
    )
    assert res.status_code == 400


# ---- the settings endpoint must not be able to change the password ----


def test_settings_cannot_write_the_password_hash(configured_client):
    """`PUT /settings` reaches `persist_override`, which can write any field.

    Without an allowlist it could overwrite `auth_password_hash` — locking the
    owner out — or clear it and drop the app back to the claimable state.
    """
    _sign_in(configured_client)
    res = configured_client.put(
        f"{PREFIX}/settings",
        json={"values": {"auth_password_hash": ""}},
    )
    assert res.status_code == 400
    assert configured_client.get(f"{PREFIX}/settings").status_code == 200


def test_settings_rejects_unknown_fields(configured_client):
    _sign_in(configured_client)
    res = configured_client.put(f"{PREFIX}/settings", json={"values": {"databse_url": "x"}})
    assert res.status_code == 400


def test_settings_still_accepts_real_provider_keys(configured_client):
    _sign_in(configured_client)
    res = configured_client.put(
        f"{PREFIX}/settings", json={"values": {"serper_api_key": "s-12345678"}}
    )
    assert res.status_code == 200
    assert res.json()["secrets"]["serper_api_key"]["set"] is True
    assert "12345678" not in str(res.json()), "the raw key must never come back"


# ---- rate limiting ----


def test_login_attempts_are_rate_limited(configured_client):
    limit = get_settings().login_rate_limit_attempts
    codes = [
        configured_client.post(f"{PREFIX}/auth/login", json={"password": "wrong-guess"}).status_code
        for _ in range(limit + 3)
    ]
    assert 429 in codes, "brute force must eventually be throttled"
    assert codes.count(401) <= limit


def test_a_good_login_clears_the_throttle(configured_client):
    for _ in range(3):
        configured_client.post(f"{PREFIX}/auth/login", json={"password": "wrong-guess"})
    _sign_in(configured_client)
    assert configured_client.get(f"{PREFIX}/settings").status_code == 200


def test_general_api_requests_are_rate_limited(configured_client, monkeypatch):
    _sign_in(configured_client)
    monkeypatch.setattr(auth_module, "api_rate_limiter", auth_module.RateLimiter(5, 60))
    codes = [configured_client.get(f"{PREFIX}/settings").status_code for _ in range(8)]
    assert codes.count(429) >= 1
    assert "Retry-After" in configured_client.get(f"{PREFIX}/settings").headers


# ---- auth_disabled ----


def test_auth_disabled_allows_local_access(client, monkeypatch):
    monkeypatch.setattr(get_settings()._base, "auth_disabled", True)
    assert client.get(f"{PREFIX}/settings").status_code == 200


def test_auth_disabled_is_refused_for_a_remote_caller(client, monkeypatch):
    """Convenience for localhost must not publish the API."""
    monkeypatch.setattr(get_settings()._base, "auth_disabled", True)
    res = client.get(f"{PREFIX}/settings", headers={"host": "example.com"})
    # TestClient reports a local client, so drive the check directly instead.
    assert res.status_code == 200

    monkeypatch.setattr(auth_module, "is_loopback", lambda request: False)
    assert client.get(f"{PREFIX}/settings").status_code == 403


def test_setup_is_refused_for_a_remote_caller(client, monkeypatch):
    # `may_claim` looks `is_loopback` up on its own module, so patching it here
    # covers both.
    monkeypatch.setattr(auth_module, "is_loopback", lambda request: False)
    res = client.post(f"{PREFIX}/auth/setup", json={"password": PASSWORD})
    assert res.status_code == 403


# ---- claiming from a private address (the Docker case) ----


def test_a_private_address_cannot_claim_by_default(client, monkeypatch):
    monkeypatch.setattr(auth_module, "client_ip", lambda request: "172.18.0.1")
    assert (
        client.post(f"{PREFIX}/auth/setup", json={"password": PASSWORD}).status_code == 403
    )


def test_a_private_address_can_claim_when_allowed(client, monkeypatch):
    """Compose publishes on loopback but Docker rewrites the source address.

    Without this opt-in the owner's own browser is refused, so the app can never
    be given a password at all.
    """
    monkeypatch.setattr(auth_module, "client_ip", lambda request: "172.18.0.1")
    monkeypatch.setattr(
        get_settings()._base, "auth_setup_allow_private_network", True
    )
    assert (
        client.post(f"{PREFIX}/auth/setup", json={"password": PASSWORD}).status_code == 201
    )


def test_a_public_address_cannot_claim_even_when_private_is_allowed(client, monkeypatch):
    """The widening is for private ranges only — it is not "allow anyone".

    A routable address, not one of the documentation ranges: `ipaddress` counts
    those as private, so 203.0.113.x would pass and prove nothing.
    """
    monkeypatch.setattr(auth_module, "client_ip", lambda request: "8.8.8.8")
    monkeypatch.setattr(
        get_settings()._base, "auth_setup_allow_private_network", True
    )
    assert (
        client.post(f"{PREFIX}/auth/setup", json={"password": PASSWORD}).status_code == 403
    )


def test_allowing_private_setup_does_not_widen_the_auth_disabled_bypass(
    client, monkeypatch
):
    """`auth_disabled` stays strictly loopback: it turns the password off entirely."""
    monkeypatch.setattr(auth_module, "client_ip", lambda request: "172.18.0.1")
    monkeypatch.setattr(
        get_settings()._base, "auth_setup_allow_private_network", True
    )
    monkeypatch.setattr(get_settings()._base, "auth_disabled", True)
    assert client.get(f"{PREFIX}/settings").status_code == 403


# ---- the sweep: every mounted route is closed ----

#: Paths that must stay reachable without a session: the health probe and the
#: routes by which one signs in.
PUBLIC_PATHS = {
    "/health",
    f"{PREFIX}/auth/status",
    f"{PREFIX}/auth/setup",
    f"{PREFIX}/auth/login",
    f"{PREFIX}/auth/logout",
    f"{PREFIX}/auth/change-password",
}

_SAMPLE_BODY = {"values": {}}


def _routes() -> list[tuple[str, str]]:
    """Every mounted v1 operation, read from the OpenAPI schema.

    The schema rather than `app.routes` because an included router is a single
    opaque node in the route list on this Starlette version — walking it would
    silently find nothing.
    """
    out: list[tuple[str, str]] = []
    for path, operations in sorted(app.openapi()["paths"].items()):
        if path in PUBLIC_PATHS or not path.startswith(PREFIX):
            continue
        for method in sorted(operations):
            if method.upper() in {"HEAD", "OPTIONS"}:
                continue
            out.append((method.upper(), path))
    return out


def test_the_sweep_actually_found_routes():
    """Guard against the sweep below silently passing on an empty list."""
    assert len(_routes()) >= 20


@pytest.mark.parametrize(("method", "path"), _routes(), ids=lambda v: str(v))
def test_every_route_rejects_an_anonymous_caller(configured_client, method, path):
    """No 2xx, and no 5xx either — a crash before the auth check is also a leak."""
    url = path.replace("{job_id}", "some-id").replace("{candidate_id}", "some-id")
    url = url.replace("{card_id}", "some-id").replace("{id}", "some-id")
    res = configured_client.request(method, url, json=_SAMPLE_BODY)
    assert res.status_code == 401, f"{method} {path} returned {res.status_code}"
