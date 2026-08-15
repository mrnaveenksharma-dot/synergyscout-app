"""Per-provider API key validation for the Settings "Test connection" feature.

Each checker makes the cheapest request that still proves the key works —
ideally a free account/balance endpoint, otherwise a single-credit probe.
For OpenAI the probe also returns the list of models the key can access,
which the Settings UI surfaces to the user.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.net import UnsafeUrlError, validate_outbound_url

logger = logging.getLogger(__name__)
settings = get_settings()

TIMEOUT = httpx.Timeout(20.0)

Checker = Callable[[httpx.AsyncClient, str], Awaitable[dict[str, Any]]]


def _safe_endpoint(base_url: str | None, path: str) -> str:
    """Resolve a caller-supplied base URL to a full endpoint, or raise.

    Only the OpenAI-compatible probes accept a URL from the caller, and only so
    the user can point the app at a local LLM. Everything else in this module
    uses a hard-coded vendor URL and never comes through here.
    """
    endpoint = ((base_url or settings.openai_base_url or "").strip() or "https://api.openai.com/v1")
    endpoint = endpoint.rstrip("/") + path
    return validate_outbound_url(
        endpoint, allow_private=settings.key_tester_allow_private_endpoints
    )

#: Settings field that holds the API key for each provider. Used by the
#: connection-status probe to know whether a provider is configured at all.
PROVIDER_KEY_FIELDS: dict[str, str] = {
    "exa": "exa_api_key",
    "serper": "serper_api_key",
    "hunter": "hunter_api_key",
    "github": "github_token",
    "openai": "openai_api_key",
    "apollo": "apollo_api_key",
    "pdl": "pdl_api_key",
    "coresignal": "coresignal_api_key",
    "quickemailverify": "quickemailverify_api_key",
    "myemailverifier": "myemailverifier_api_key",
    "zerobounce": "zerobounce_api_key",
    "billionverify": "billionverify_api_key",
    "brightdata": "brightdata_api_key",
    "resend": "resend_api_key",
}

def _ok(message: str, **detail: Any) -> dict[str, Any]:
    return {"ok": True, "message": message, "detail": detail}


def _fail(message: str) -> dict[str, Any]:
    return {"ok": False, "message": message, "detail": {}}


# --------------------------------------------------------------------------
# OpenAI — the special case: list accessible models
# --------------------------------------------------------------------------


async def _check_openai(client: httpx.AsyncClient, key: str, base_url: str | None = None) -> dict[str, Any]:
    try:
        endpoint = _safe_endpoint(base_url, "/models")
    except UnsafeUrlError as exc:
        return _fail(str(exc))
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    resp = await client.get(endpoint, headers=headers, follow_redirects=False)
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.is_redirect:
        return _fail("Endpoint redirected — point the base URL at the real address")
    if resp.status_code != 200:
        return _fail(f"Endpoint {endpoint} responded HTTP {resp.status_code}")
    models = sorted({m.get("id", "") for m in resp.json().get("data", []) if m.get("id")})
    if not models:
        return _fail("Key accepted but no models returned")
    return _ok(f"Connected — {len(models)} models accessible", models=models)


async def verify_model_connection(base_url: str, api_key: str, model: str) -> dict[str, Any]:
    """Verify a specific model actually responds by sending a tiny chat request.

    Listing ``/models`` only proves the endpoint accepts the key — many local
    servers (OmniRouter, Ollama, LM Studio) return the full catalogue even for
    models that aren't loaded or don't exist. A 1-token completion is the
    cheapest request that proves the named model is usable right now.
    """
    if not model.strip():
        return _fail("Enter a model name first")
    try:
        endpoint = _safe_endpoint(base_url, "/chat/completions")
    except UnsafeUrlError as exc:
        return _fail(str(exc))
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "Reply with the single word: OK"}],
        "max_tokens": 5,
        "temperature": 0,
    }
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(endpoint, json=payload, headers=headers, follow_redirects=False)
    except httpx.HTTPError as exc:
        return _fail(f"Request failed: {exc}")
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code == 404:
        return _fail(f"Model '{model}' not found (404) — check the model name")
    if resp.status_code == 429:
        return _fail("Rate limited (429) — the server is busy, try again shortly")
    if resp.is_redirect:
        return _fail("Endpoint redirected — point the base URL at the real address")
    if resp.status_code != 200:
        # The status code is reported but not the body. Echoing the body back
        # would turn this probe into a way to read whatever the server can reach.
        return _fail(f"Model responded HTTP {resp.status_code}")
    return _ok(f"Model '{model}' is connected and responding")


async def _probe_one(client: httpx.AsyncClient, provider: str, key: str, base_url: str | None = None) -> dict[str, Any]:
    if provider == "openai":
        return await _check_openai(client, key, base_url=base_url)
    return await CHECKERS[provider](client, key)


async def run_connection_checks() -> dict[str, dict[str, Any]]:
    """Probe every configured provider concurrently.

    Returns ``{provider: {configured, ok, message}}``. Providers without a key
    are reported as ``configured: False`` (the UI renders them amber) — they
    aren't probed at all. The ``openai`` provider counts as configured when a
    base URL or model is set too, because local OpenAI-compatible servers
    (OmniRouter, Ollama, LM Studio) often need no API key.
    """
    results: dict[str, dict[str, Any]] = {}
    pending: list[tuple[str, str, str | None]] = []
    for provider, field in PROVIDER_KEY_FIELDS.items():
        key = (getattr(settings, field, "") or "").strip()
        if provider == "openai":
            base_url = (settings.openai_base_url or "").strip()
            model = (settings.openai_chat_model or "").strip()
            configured = bool(key or base_url or model)
            if not configured:
                results[provider] = {"configured": False, "ok": None, "message": "Not configured"}
                continue
            pending.append((provider, key or "local", base_url or None))
            continue
        if not key:
            results[provider] = {"configured": False, "ok": None, "message": "Not configured"}
            continue
        pending.append((provider, key, None))

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        outcomes = await asyncio.gather(
            *(_probe_one(client, p, k, b) for p, k, b in pending),
            return_exceptions=True,
        )
    for (provider, _key, _base), outcome in zip(pending, outcomes):
        if isinstance(outcome, BaseException):
            results[provider] = {
                "configured": True,
                "ok": False,
                "message": f"Request failed: {outcome}",
            }
        else:
            results[provider] = {"configured": True, "ok": outcome.get("ok"), "message": outcome.get("message")}
    return results


# --------------------------------------------------------------------------
# Search providers
# --------------------------------------------------------------------------


async def _check_exa(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.post(
        "https://api.exa.ai/search",
        headers={"x-api-key": key, "Content-Type": "application/json"},
        json={"query": "test", "numResults": 1},
    )
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"Exa responded HTTP {resp.status_code}")
    return _ok("Connected — search API reachable")


async def _check_serper(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.post(
        "https://google.serper.dev/search",
        headers={"X-API-KEY": key, "Content-Type": "application/json"},
        json={"q": "test", "num": 1},
    )
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"Serper responded HTTP {resp.status_code}")
    return _ok("Connected — search API reachable")


async def _check_brightdata(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.get(
        "https://api.brightdata.com/zone/get_all_zones",
        headers={"Authorization": f"Bearer {key}"},
    )
    if resp.status_code == 401:
        return _fail("API token rejected (401)")
    if resp.status_code != 200:
        return _fail(f"Bright Data responded HTTP {resp.status_code}")
    zones = resp.json()
    if isinstance(zones, list):
        return _ok(f"Connected — {len(zones)} zone(s)", zones=len(zones))
    return _ok("Connected — account API reachable")


# --------------------------------------------------------------------------
# People providers
# --------------------------------------------------------------------------


async def _check_hunter(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.get(
        "https://api.hunter.io/v2/account",
        params={"api_key": key},
    )
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"Hunter responded HTTP {resp.status_code}")
    data = resp.json().get("data", {})
    plan = data.get("plan_name")
    used = data.get("requests_used")
    total = data.get("requests_total")
    msg = "Connected"
    detail: dict[str, Any] = {}
    if plan:
        msg += f" — plan {plan}"
        detail["plan"] = plan
    if isinstance(used, int) and isinstance(total, int):
        msg += f" ({used}/{total} used)"
        detail["credits_remaining"] = max(0, total - used)
    return _ok(msg, **detail)


async def _check_apollo(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.get(
        "https://api.apollo.io/v1/auth/health_check",
        headers={"X-Api-Key": key},
    )
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"Apollo responded HTTP {resp.status_code}")
    return _ok("Connected — account API reachable")


async def _check_pdl(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.head(
        "https://api.peopledatalabs.com/v5/person/enrich",
        headers={"X-Api-Key": key},
    )
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"PDL responded HTTP {resp.status_code}")
    remaining = resp.headers.get("x-totallimit-remaining")
    if remaining:
        return _ok(f"Connected — {remaining} credits remaining", credits_remaining=int(remaining))
    return _ok("Connected — account API reachable")


async def _check_coresignal(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.post(
        "https://api.coresignal.com/api/v1/linkedin/member/search",
        headers={"Authorization": key, "Content-Type": "application/json"},
        json={"filters": {"current_job_title": "__synergyscout_probe__"}, "size": 1},
    )
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code == 402:
        return _fail("Connected but insufficient credits")
    if resp.status_code != 200:
        return _fail(f"Coresignal responded HTTP {resp.status_code}")
    remaining = resp.headers.get("x-credits-remaining")
    if remaining:
        return _ok(f"Connected — {remaining} credits remaining", credits_remaining=int(remaining))
    return _ok("Connected — account API reachable")


# --------------------------------------------------------------------------
# Email verification providers
# --------------------------------------------------------------------------


async def _check_quickemailverify(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.get(
        "https://api.quickemailverification.com/v1/verify/sandbox",
        params={"apikey": key, "email": "test@example.com"},
    )
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"QuickEmailVerify responded HTTP {resp.status_code}")
    remaining = resp.headers.get("X-QEV-Remaining-Credits")
    if remaining:
        return _ok(f"Connected — {remaining} credits remaining", credits_remaining=int(remaining))
    return _ok("Connected — verification API reachable")


async def _check_myemailverifier(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.get(f"https://client.myemailverifier.com/verifier/getcredits/{key}")
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"MyEmailVerifier responded HTTP {resp.status_code}")
    credits = resp.json().get("Credits")
    if credits is None:
        return _fail("Key accepted but no credit data returned")
    return _ok(f"Connected — {credits} credits remaining", credits_remaining=int(credits))


async def _check_zerobounce(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.get(
        "https://api.zerobounce.net/v2/getcredits",
        params={"api_key": key},
    )
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"ZeroBounce responded HTTP {resp.status_code}")
    credits = resp.json().get("Credits")
    if credits is None or credits == -1:
        return _fail("API key invalid (Credits: -1)")
    return _ok(f"Connected — {credits} credits remaining", credits_remaining=int(credits))


async def _check_billionverify(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.get(
        "https://api.billionverify.com/v1/credits",
        headers={"BV-API-KEY": key},
    )
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"BillionVerify responded HTTP {resp.status_code}")
    data = resp.json().get("data", {})
    balance = data.get("credits_balance")
    if balance is None:
        return _ok("Connected — account API reachable")
    return _ok(f"Connected — {balance} credits remaining", credits_remaining=int(balance))


# --------------------------------------------------------------------------
# GitHub (not part of federation, still surfaced in Settings)
# --------------------------------------------------------------------------


async def _check_github(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    resp = await client.get(
        "https://api.github.com/user",
        headers={"Authorization": f"Bearer {key}", "User-Agent": "synergyscout"},
    )
    if resp.status_code in (401, 403):
        return _fail("Token rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"GitHub responded HTTP {resp.status_code}")
    login = resp.json().get("login")
    msg = "Connected"
    if login:
        msg += f" as {login}"
    return _ok(msg)


# --------------------------------------------------------------------------
# Outreach email
# --------------------------------------------------------------------------


async def _check_resend(client: httpx.AsyncClient, key: str) -> dict[str, Any]:
    """Check the Resend key and, more usefully, whether a domain is verified.

    A valid key is not enough to send: Resend only accepts mail from a domain
    you have verified in its dashboard. Listing domains is free and tells the
    user which of the two things is still missing, which is the difference
    between "connected" and "connected but nothing will send yet".
    """
    resp = await client.get(
        "https://api.resend.com/domains",
        headers={"Authorization": f"Bearer {key}"},
    )
    if resp.status_code in (401, 403):
        return _fail("API key rejected (401/403)")
    if resp.status_code != 200:
        return _fail(f"Resend responded HTTP {resp.status_code}")
    data = resp.json().get("data") or []
    verified = [
        d.get("name")
        for d in data
        if isinstance(d, dict) and d.get("status") == "verified" and d.get("name")
    ]
    if not data:
        return _ok(
            "Key works, but no sending domain is set up yet — add and verify a "
            "domain in the Resend dashboard before sending",
            domains=[],
        )
    if not verified:
        pending = ", ".join(
            str(d.get("name")) for d in data if isinstance(d, dict) and d.get("name")
        )
        return _ok(
            f"Key works, but no domain is verified yet (pending: {pending}) — "
            "finish DNS verification in Resend before sending",
            domains=[],
        )
    return _ok(
        f"Connected — can send from {', '.join(str(v) for v in verified)}",
        domains=verified,
    )


CHECKERS: dict[str, Checker] = {
    "exa": _check_exa,
    "serper": _check_serper,
    "hunter": _check_hunter,
    "github": _check_github,
    "openai": _check_openai,
    "apollo": _check_apollo,
    "pdl": _check_pdl,
    "coresignal": _check_coresignal,
    "quickemailverify": _check_quickemailverify,
    "myemailverifier": _check_myemailverifier,
    "zerobounce": _check_zerobounce,
    "billionverify": _check_billionverify,
    "brightdata": _check_brightdata,
    "resend": _check_resend,
}


async def test_key(provider: str, api_key: str, base_url: str | None = None) -> dict[str, Any]:
    """Validate one provider key. Returns {'ok', 'message', 'detail'}.

    ``base_url`` is honoured for the 'openai' provider so a local
    OpenAI-compatible server can be tested from the Settings UI.
    """
    checker = CHECKERS.get(provider)
    if checker is None:
        return {"ok": False, "message": f"Unknown provider: {provider}", "detail": {}}
    if not api_key.strip() and provider != "openai":
        return {"ok": False, "message": "Enter an API key first", "detail": {}}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            if provider == "openai":
                return await _check_openai(client, api_key.strip(), base_url=base_url)
            return await checker(client, api_key.strip())
    except httpx.HTTPError as exc:
        logger.warning("key test %s failed: %s", provider, exc)
        return {"ok": False, "message": f"Request failed: {exc}", "detail": {}}
