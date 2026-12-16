"""Authentication: first-run setup, login, logout, and who-am-I.

These are the only routes not behind `require_auth` — everything else in the v1
router is gated. Each one is individually rate limited, and `/auth/setup` is
additionally restricted to connections from this machine.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.auth import (
    AUTH_PASSWORD_HASH_KEY,
    api_rate_limiter,
    client_ip,
    current_password_hash,
    enforce_rate_limit,
    is_configured,
    is_loopback,
    login_rate_limiter,
    may_claim,
)
from app.core.config import get_settings
from app.core.runtime_settings import persist_override
from app.core.security import (
    SESSION_COOKIE,
    hash_password,
    issue_session_token,
    session_expiry,
    verify_password,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

MIN_PASSWORD_LENGTH = 10


class SetupRequest(BaseModel):
    password: str = Field(..., min_length=MIN_PASSWORD_LENGTH, max_length=200)


class LoginRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=200)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=200)
    new_password: str = Field(..., min_length=MIN_PASSWORD_LENGTH, max_length=200)


def _set_session_cookie(response: Response, token: str, ttl: int) -> None:
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=ttl,
        httponly=True,  # unreadable from JavaScript, so XSS cannot steal it
        samesite="none",  # blocks cross-site form posts while keeping normal use working
        secure=bool(settings.auth_cookie_secure),
        path="/",
    )


def _rate_limit_login(request: Request) -> None:
    allowed, retry_after = login_rate_limiter.check(client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many sign-in attempts. Wait a few minutes and try again.",
            headers={"Retry-After": str(retry_after)},
        )


@router.get("/status")
async def auth_status(request: Request) -> dict:
    """Whether a password exists and whether this caller is signed in.

    The frontend calls this on load to decide between the setup screen, the
    sign-in screen, and the app. Unauthenticated by necessity, so it reveals
    only those two booleans.
    """
    enforce_rate_limit(request)
    settings = get_settings()
    password_hash = current_password_hash()
    token = request.cookies.get(SESSION_COOKIE) or ""
    expires_at = session_expiry(token, password_hash) if password_hash else None
    bypassed = bool(settings.auth_disabled) and is_loopback(request)
    return {
        "configured": bool(password_hash),
        "authenticated": bypassed or expires_at is not None,
        "auth_disabled": bool(settings.auth_disabled),
        "expires_at": expires_at,
        "can_setup": may_claim(request),
        "min_password_length": MIN_PASSWORD_LENGTH,
    }


@router.post("/setup", status_code=status.HTTP_201_CREATED)
async def setup(
    req: SetupRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Set the password on first run. Only callable once, and only locally."""
    _rate_limit_login(request)

    if not may_claim(request):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="First-time setup must be done from the computer running Synergy Scout.",
        )
    if is_configured():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A password is already set. Sign in, or change it from Settings.",
        )

    password_hash = hash_password(req.password)
    await persist_override(db, AUTH_PASSWORD_HASH_KEY, password_hash)
    await db.commit()

    settings = get_settings()
    ttl = int(settings.auth_session_ttl_seconds)
    _set_session_cookie(response, issue_session_token(password_hash, ttl), ttl)
    login_rate_limiter.reset(client_ip(request))
    logger.info("password set; API is now authenticated")
    return {"status": "ok", "authenticated": True}


@router.post("/login")
async def login(
    req: LoginRequest,
    request: Request,
    response: Response,
) -> dict:
    """Exchange the password for a session cookie."""
    _rate_limit_login(request)

    password_hash = current_password_hash()
    if not password_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No password set yet. Finish setup first.",
        )
    if not verify_password(req.password, password_hash):
        # Same message either way, and no hint about which part was wrong.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect password.",
        )

    ttl = int(get_settings().auth_session_ttl_seconds)
    token = issue_session_token(password_hash, ttl)
    _set_session_cookie(response, token, ttl)
    login_rate_limiter.reset(client_ip(request))
    # A successful sign-in also clears the general bucket, so being locked out of
    # the API by a runaway script is recoverable by signing in again.
    api_rate_limiter.reset(client_ip(request))
    return {"status": "ok", "authenticated": True, "token": token}


@router.post("/logout")
async def logout(request: Request, response: Response) -> dict:
    """Clear the session cookie. Safe to call when not signed in."""
    enforce_rate_limit(request)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"status": "ok", "authenticated": False}


@router.post("/change-password")
async def change_password(
    req: ChangePasswordRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Replace the password. Requires the current one.

    Changing it re-keys session signing, so every other signed-in browser is
    logged out. This caller gets a fresh cookie so they stay in.
    """
    _rate_limit_login(request)

    password_hash = current_password_hash()
    if not password_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No password set yet. Finish setup first.",
        )
    if not verify_password(req.current_password, password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )
    if verify_password(req.new_password, password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The new password must be different from the current one.",
        )

    new_hash = hash_password(req.new_password)
    await persist_override(db, AUTH_PASSWORD_HASH_KEY, new_hash)
    await db.commit()

    ttl = int(get_settings().auth_session_ttl_seconds)
    _set_session_cookie(response, issue_session_token(new_hash, ttl), ttl)
    login_rate_limiter.reset(client_ip(request))
    logger.info("password changed; existing sessions invalidated")
    return {"status": "ok", "authenticated": True}
