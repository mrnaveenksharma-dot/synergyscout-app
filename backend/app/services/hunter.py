"""Hunter.io client: company domain lookup and email discovery.

Two calls, in the order the waterfall needs them:

1. :func:`find_company_domain` turns a company *name* ("Razorpay") into its real
   website domain ("razorpay.com"). This step exists because the pipeline only
   ever learns a company name from a profile headline, and every email guess
   needs a domain. The previous approach — lowercase the name, strip spaces,
   append ".com" — is wrong for most companies (razorpay.com happens to work;
   "Tata Consultancy Services" does not become tataconsultancyservices.com).

2. :func:`find_email` asks Hunter for the actual address, given a name and that
   domain. Hunter knows each company's real address pattern from its crawl, so
   this beats guessing first.last@ and then hoping a verifier agrees.

Both calls are metered. Hunter's free plan is small (25 searches and 50
verifications a month at the time of writing), so results are cached in-process
for the life of the worker and every call is booked against a quota counter.
"""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

TIMEOUT = httpx.Timeout(20.0)

DOMAIN_SEARCH_URL = "https://api.hunter.io/v2/domain-search"
EMAIL_FINDER_URL = "https://api.hunter.io/v2/email-finder"

#: Company names that carry no information — a domain lookup on these would
#: burn a search credit and come back with something unrelated.
_GENERIC_COMPANY = frozenset(
    {
        "freelance",
        "freelancer",
        "self employed",
        "self-employed",
        "selfemployed",
        "independent",
        "consultant",
        "contractor",
        "student",
        "unemployed",
        "open to work",
        "various",
        "confidential",
        "n/a",
        "na",
        "none",
    }
)

#: Free-mail domains. If Hunter hands one of these back as a "company domain"
#: the lookup has failed — an address at gmail.com tells us nothing about where
#: the person works, and guessing name@gmail.com is not a real lead.
_FREEMAIL = frozenset(
    {
        "gmail.com",
        "googlemail.com",
        "yahoo.com",
        "yahoo.co.in",
        "hotmail.com",
        "outlook.com",
        "live.com",
        "icloud.com",
        "me.com",
        "aol.com",
        "protonmail.com",
        "proton.me",
        "zoho.com",
        "mail.com",
        "yandex.com",
        "gmx.com",
        "rediffmail.com",
    }
)

#: Cache keyed on the normalised company name. A sourcing run sees the same
#: employers over and over (twenty candidates, six companies), and a repeat
#: lookup would spend a credit to learn what we already know. ``None`` is cached
#: too, so a company Hunter cannot resolve is only ever asked about once.
_domain_cache: dict[str, str | None] = {}

_DOMAIN_RE = re.compile(r"^[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$")


def _normalise_company(name: str | None) -> str | None:
    """Strip legal suffixes and punctuation so the cache and Hunter both hit.

    "Razorpay Software Pvt. Ltd." and "Razorpay" should be one lookup, not two.
    Returns ``None`` when nothing usable is left.
    """
    if not name:
        return None
    text = name.strip().lower()
    # Anything after a separator is usually a tagline, not the company.
    text = re.split(r"\s*[|·—–]\s*", text)[0]
    # Checked before punctuation is stripped as well as after, because stripping
    # turns "n/a" into "n a", which no longer matches the list.
    if text.strip() in _GENERIC_COMPANY:
        return None
    text = re.sub(
        r"\b(private limited|pvt\.? ?ltd\.?|pvt\.?|p\.? ?ltd\.?|ltd\.?|limited"
        r"|llc|l\.l\.c\.?|inc\.?|incorporated|corp\.?|corporation|co\.?"
        r"|gmbh|s\.?a\.?|b\.?v\.?|plc|llp|technologies|technology|labs|group"
        r"|holdings|solutions|systems|services)\b",
        " ",
        text,
    )
    text = re.sub(r"[^a-z0-9&+ ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text or text in _GENERIC_COMPANY or len(text) < 2:
        return None
    return text


def _clean_domain(value: Any) -> str | None:
    """Validate a domain string from Hunter and reject free-mail providers."""
    if not isinstance(value, str):
        return None
    domain = value.strip().lower().removeprefix("www.")
    if not _DOMAIN_RE.match(domain) or domain in _FREEMAIL:
        return None
    return domain


async def _get(client: httpx.AsyncClient, url: str, params: dict[str, str]) -> dict[str, Any] | None:
    """GET a Hunter endpoint. Returns the parsed body, or ``None`` on failure.

    Hunter's error codes are worth distinguishing in the log: 401 means the key
    is wrong, 429 means the free plan is spent for the month. Both look like
    "no result" to the caller, but only one of them is worth the user's
    attention, so they are logged at different levels.
    """
    try:
        resp = await client.get(url, params=params)
    except httpx.HTTPError as exc:
        logger.warning("hunter %s request failed: %s", url.rsplit("/", 1)[-1], exc)
        return None
    if resp.status_code in (401, 403):
        logger.error("hunter rejected the API key (HTTP %s) — check Settings", resp.status_code)
        return None
    if resp.status_code == 429:
        logger.warning("hunter quota exhausted (HTTP 429) — falling back")
        return None
    if resp.status_code != 200:
        logger.warning("hunter %s -> HTTP %s", url.rsplit("/", 1)[-1], resp.status_code)
        return None
    try:
        return resp.json()
    except ValueError:
        logger.warning("hunter returned a non-JSON body")
        return None


async def find_company_domain(
    company_name: str | None, client: httpx.AsyncClient | None = None
) -> str | None:
    """Resolve a company name to its website domain via Hunter's domain search.

    Returns ``None`` when the name is unusable, Hunter has no match, the key is
    missing, or the quota is spent — the waterfall treats all of those the same
    way and moves on to its next step.
    """
    normalised = _normalise_company(company_name)
    if not normalised:
        return None
    if normalised in _domain_cache:
        return _domain_cache[normalised]
    if not settings.hunter_api_key:
        return None

    # Imported here rather than at module scope: providers imports nothing from
    # this module today, but the pair is close enough that a top-level import
    # would be a cycle waiting to happen.
    from app.services import providers

    if not providers.reserve("hunter_find"):
        return None

    params = {
        "company": normalised,
        "api_key": settings.hunter_api_key,
        # One address is enough to learn the domain; asking for more costs the
        # same credit but returns a bigger payload.
        "limit": "1",
    }
    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=TIMEOUT)
    try:
        data = await _get(client, DOMAIN_SEARCH_URL, params)
    finally:
        if owns_client:
            await client.aclose()

    domain = _clean_domain((data or {}).get("data", {}).get("domain"))
    _domain_cache[normalised] = domain
    if domain:
        logger.info("hunter resolved company %r -> %s", company_name, domain)
    else:
        logger.info("hunter could not resolve a domain for company %r", company_name)
    return domain


async def find_email(
    full_name: str, domain: str, client: httpx.AsyncClient | None = None
) -> dict[str, Any] | None:
    """Ask Hunter for this person's address at this company.

    Returns ``{"email", "score", "verified", "pattern"}`` or ``None``. ``score``
    is Hunter's own 0-100 confidence; the caller converts it to the 0-1 scale
    the rest of the app uses. A result is only returned when Hunter actually
    produced an address — a 200 response with a null email is a miss, not a hit.
    """
    if not full_name.strip() or not domain.strip() or not settings.hunter_api_key:
        return None

    from app.services import providers

    if not providers.reserve("hunter_find"):
        return None

    params = {
        "full_name": full_name.strip(),
        "domain": domain.strip(),
        "api_key": settings.hunter_api_key,
    }
    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=TIMEOUT)
    try:
        data = await _get(client, EMAIL_FINDER_URL, params)
    finally:
        if owns_client:
            await client.aclose()

    payload = (data or {}).get("data") or {}
    email = payload.get("email")
    if not isinstance(email, str) or "@" not in email:
        return None

    score = payload.get("score")
    score = score if isinstance(score, int) else 0
    # Hunter reports its own verification result separately from the score.
    verification = payload.get("verification") or {}
    verified = verification.get("status") in ("valid", "accept_all")

    logger.info("hunter found %s for %r at %s (score %s)", email, full_name, domain, score)
    return {
        "email": email,
        "score": score,
        "verified": bool(verified),
        "pattern": payload.get("pattern") or "",
    }


def clear_domain_cache() -> None:
    """Drop the cached company->domain map. Used by tests."""
    _domain_cache.clear()
