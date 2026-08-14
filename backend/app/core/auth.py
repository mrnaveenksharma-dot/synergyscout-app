"""The authentication dependency every API route depends on.

Design, and why:

* **One account, no user table.** There is one operator. A users table, roles and
  a registration flow would all be scaffolding around a single row.
* **The password hash lives in `app_settings`**, the same runtime-override table
  the Settings screen already writes, so it survives restarts and can be changed
  from the UI. `.env` can pin it instead for a deployment that prefers config.
* **First-run claim is loopback-only.** Until a password is set the API cannot be
  used at all, and the endpoint that sets one refuses connections that did not
  come from this machine. So an exposed-but-unconfigured instance cannot be
  claimed by whoever finds it first.
* **`auth_disabled` is refused off loopback.** Convenience for local development
  must not be able to silently publish `PUT /settings`, which writes API keys.
"""

from __future__ import annotations

import ipaddress
import logging

from fastapi import HTTPException, Request, status

from app.core.config import get_settings
from app.core.rate_limit import RateLimiter
from app.core.security import SESSION_COOKIE, is_session_valid

logger = logging.getLogger(__name__)

AUTH_PASSWORD_HASH_KEY = "auth_password_hash"

_settings = get_settings()
api_rate_limiter = RateLimiter(
    _settings.rate_limit_requests, _settings.rate_limit_window_seconds
)
login_rate_limiter = RateLimiter(
    _settings.login_rate_limit_attempts, _settings.login_rate_limit_window_seconds
)


def current_password_hash() -> str | None:
    """The active password hash, or ``None`` when the app is unclaimed.

    Read through ``get_settings()`` so the DB overlay wins over ``.env`` — that
    is what makes a password change from the UI take effect immediately.
    """
    return get_settings().auth_password_hash or None


def is_configured() -> bool:
    return bool(current_password_hash())


def client_ip(request: Request) -> str:
    """The caller's address.

    `X-Forwarded-For` is deliberately ignored: nothing here terminates TLS or
    proxies, so the header would be attacker-controlled and would turn the rate
    limiter into a no-op.
    """
    return request.client.host if request.client else "unknown"


def is_loopback(request: Request) -> bool:
    host = client_ip(request)
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        # A Unix-socket or test transport has no IP. `testclient` reports
        # "testclient", which is local by definition.
        return host in {"testclient", "unknown", "localhost"}


def may_claim(request: Request) -> bool:
    """Whether this caller is allowed to set the first password.

    Loopback always. Private ranges only when
    ``AUTH_SETUP_ALLOW_PRIVATE_NETWORK`` is set, which exists because Docker
    rewrites a forwarded request's source address to the bridge gateway — under
    Compose the owner's own browser arrives as 172.x.x.x and would otherwise be
    locked out of setting a password at all.

    Deliberately separate from :func:`is_loopback`: this widens *claiming only*.
    The ``auth_disabled`` bypass stays strictly loopback, because that one turns
    the password check off entirely.
    """
    if is_loopback(request):
        return True
    if not get_settings().auth_setup_allow_private_network:
        return False
    try:
        return ipaddress.ip_address(client_ip(request)).is_private
    except ValueError:
        return False


def enforce_rate_limit(request: Request) -> None:
    allowed, retry_after = api_rate_limiter.check(client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please slow down.",
            headers={"Retry-After": str(retry_after)},
        )


async def require_auth(request: Request) -> None:
    """Gate every API route: rate limit, then session cookie.

    Mounted once on the v1 router, so a new endpoint file is protected by
    existing without anyone having to remember to add a decorator. Takes no
    database session — the password hash is read from the settings overlay, so
    checking a cookie costs no connection from the pool.
    """
    enforce_rate_limit(request)

    settings = get_settings()

    if settings.auth_disabled:
        if not is_loopback(request):
            # Refuse rather than serve: an exposed instance with auth switched
            # off is the worst possible outcome, and failing loudly here is how
            # that gets noticed.
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "AUTH_DISABLED is only honoured for local connections. "
                    "Unset it and set a password to use this API remotely."
                ),
            )
        return

    password_hash = current_password_hash()
    if not password_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not set up yet. Create a password first at POST /auth/setup.",
            headers={"X-Synergyscout-Setup-Required": "1"},
        )

    token = request.cookies.get(SESSION_COOKIE) or ""
    if not token:
        header = request.headers.get("Authorization", "")
        if header.lower().startswith("bearer "):
            token = header[7:].strip()

    if not is_session_valid(token, password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
