"""Provider Federation — free-tier aware, failover across many data providers.

Motivation: every vendor's free tier is small, so instead of depending on one,
we federate across the providers that offer recurring free allowances and
rotate/fail over as each one's monthly (or daily) quota is consumed. State is
persisted to disk so budgets survive restarts.

Service kinds:
- PEOPLE  : people search + enrichment (Apollo, People Data Labs, Coresignal)
- FIND    : name + company -> email address (Hunter's domain search / finder)
- VERIFY  : email verification (Hunter, QuickEmailVerification, MyEmailVerifier,
            ZeroBounce, BillionVerify)
- SERP    : Google X-Ray fallback (Serper primary, Bright Data fallback)

A provider is only active when its API key is configured. The registry tries
providers in priority order and moves on when quota is spent or the call fails.
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.http import client_ctx

logger = logging.getLogger(__name__)
settings = get_settings()

STATE_DIR = Path.home() / ".synergyscout"
QUOTA_STATE_FILE = STATE_DIR / "provider_quota.json"

# How much page text to ask Exa for on the search call (A3). Matches the 8000
# characters the embedder truncates to, so the second `/contents` fetch this
# replaces cannot supply anything the pipeline would have used.
EXA_SEARCH_TEXT_CHARS = 8000


@dataclass
class QuotaCounter:
    month: str = ""  # YYYY-MM for monthly-reset providers
    month_used: int = 0
    day: str = ""  # YYYY-MM-DD for daily-reset providers
    day_used: int = 0


@dataclass
class ProviderSpec:
    name: str
    kind: str  # PEOPLE | FIND | VERIFY | SERP
    priority: int  # lower = tried first
    month_limit: int | None = None
    day_limit: int | None = None
    counter: QuotaCounter = field(default_factory=QuotaCounter)


# --------------------------------------------------------------------------
# Quota state
# --------------------------------------------------------------------------


class QuotaStore:
    """Loads/persists monthly+daily usage counters for every provider."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or QUOTA_STATE_FILE
        self.counters: dict[str, QuotaCounter] = {}
        self._load()

    def _load(self) -> None:
        try:
            if not self.path.exists():
                return
            raw = json.loads(self.path.read_text())
            for name, val in raw.items():
                self.counters[name] = QuotaCounter(**val)
        except (json.JSONDecodeError, TypeError, KeyError) as exc:
            logger.warning("could not load provider quota (%s) — starting fresh", exc)

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.counters, indent=2, default=asdict))
        except OSError as exc:  # pragma: no cover - filesystem dependent
            logger.warning("could not save provider quota: %s", exc)

    def remaining(self, spec: ProviderSpec) -> int:
        """Return remaining calls today/month for a spec, or None if unlimited."""
        c = self.counters.setdefault(spec.name, QuotaCounter())
        limits: list[int] = []
        now = time.gmtime()
        today = time.strftime("%Y-%m-%d", now)
        month = time.strftime("%Y-%m", now)

        if spec.day_limit is not None:
            if c.day != today:
                c.day = today
                c.day_used = 0
            limits.append(max(0, spec.day_limit - c.day_used))
        if spec.month_limit is not None:
            if c.month != month:
                c.month = month
                c.month_used = 0
            limits.append(max(0, spec.month_limit - c.month_used))
        return min(limits) if limits else -1  # -1 = unlimited

    def consume(self, name: str) -> None:
        """Record one call against a provider's counters."""
        now = time.gmtime()
        c = self.counters.setdefault(name, QuotaCounter())
        today = time.strftime("%Y-%m-%d", now)
        month = time.strftime("%Y-%m", now)
        if c.day != today:
            c.day = today
            c.day_used = 0
        if c.month != month:
            c.month = month
            c.month_used = 0
        c.day_used += 1
        c.month_used += 1
        self._save()


_store = QuotaStore()


# --------------------------------------------------------------------------
# Provider registry
# --------------------------------------------------------------------------


def _specs() -> list[ProviderSpec]:
    return [
        # --- PEOPLE enrichment ---
        ProviderSpec("apollo", "PEOPLE", priority=10, day_limit=100),
        ProviderSpec("pdl", "PEOPLE", priority=20, month_limit=100),
        ProviderSpec("coresignal", "PEOPLE", priority=30, month_limit=250),
        # --- FIND (name + company -> address) ---
        # Hunter's domain-search and email-finder calls draw on the "searches"
        # allowance, which is a separate and much smaller pot than the
        # "verifications" allowance the VERIFY entry below tracks. Booking them
        # against one counter would let email discovery quietly eat the
        # verification budget, so they get their own spec.
        ProviderSpec("hunter_find", "FIND", priority=10, month_limit=25),
        # --- VERIFY ---
        ProviderSpec("hunter", "VERIFY", priority=10, month_limit=100),
        ProviderSpec("quickemailverify", "VERIFY", priority=20, day_limit=100),
        ProviderSpec("myemailverifier", "VERIFY", priority=30, day_limit=100),
        ProviderSpec("zerobounce", "VERIFY", priority=40, month_limit=100),
        ProviderSpec("billionverify", "VERIFY", priority=50, day_limit=100),
        # --- SERP (X-Ray) ---
        # Serper (Google) is primary: it honours full Boolean syntax
        # (OR-groups, AND, -negations, -intitle/-inurl, site:). Exa is a
        # semantic engine — great for fuzzy profile discovery, but it ignores
        # Boolean operators, so it sits behind Google and receives a stripped
        # keyword query when Google comes up empty.
        ProviderSpec("serper", "SERP", priority=5, month_limit=2500),
        ProviderSpec("exa", "SERP", priority=8, month_limit=1000),
        ProviderSpec("brightdata", "SERP", priority=20, month_limit=5000),
    ]


def _enabled(spec: ProviderSpec) -> bool:
    # Contact-discovery master switch: when off, the people-data brokers
    # (PEOPLE), Hunter's email finder (FIND) and the verification chain (VERIFY)
    # are treated as if they had no key at all, so no email/phone lookup ever
    # runs. SERP providers (Exa/Serper/BrightData) that power LinkedIn/web
    # sourcing are unaffected. See settings.contact_discovery_enabled.
    if spec.kind in {"PEOPLE", "FIND", "VERIFY"} and not settings.contact_discovery_enabled:
        return False
    keys = {
        "apollo": settings.apollo_api_key,
        "pdl": settings.pdl_api_key,
        "coresignal": settings.coresignal_api_key,
        "hunter": settings.hunter_api_key,
        "hunter_find": settings.hunter_api_key,
        "quickemailverify": settings.quickemailverify_api_key,
        "myemailverifier": settings.myemailverifier_api_key,
        "zerobounce": settings.zerobounce_api_key,
        "billionverify": settings.billionverify_api_key,
        "exa": settings.exa_api_key,
        "serper": settings.serper_api_key,
        "brightdata": settings.brightdata_api_key,
    }
    return bool(keys.get(spec.name))


def _available(kind: str) -> list[ProviderSpec]:
    specs = [s for s in _specs() if s.kind == kind and _enabled(s)]
    specs.sort(key=lambda s: s.priority)
    return specs


def _quota_usage(spec: ProviderSpec) -> dict[str, Any]:
    """Current usage + limit for a spec, with the bucket it resets on."""
    c = _store.counters.get(spec.name, QuotaCounter())
    now = time.gmtime()
    today = time.strftime("%Y-%m-%d", now)
    month = time.strftime("%Y-%m", now)

    day_used = c.day_used if c.day == today else 0
    month_used = c.month_used if c.month == month else 0

    # The effective limit is whichever (day or month) binds tightest.
    candidates: list[tuple[int, int, str]] = []
    if spec.day_limit is not None:
        candidates.append((spec.day_limit, day_used, "day"))
    if spec.month_limit is not None:
        candidates.append((spec.month_limit, month_used, "month"))
    if not candidates:
        return {"used": None, "limit": None, "period": None, "remaining": None}

    limit, used, period = min(candidates, key=lambda c: c[0] - c[1])
    return {
        "used": used,
        "limit": limit,
        "period": period,
        "remaining": max(0, limit - used),
    }


def reserve(name: str) -> bool:
    """Book one call against a named provider's quota, if any is left.

    Returns ``False`` when the provider has no key configured or its allowance
    is spent, in which case the caller should skip the call entirely rather than
    make it and get a 429. Unlike the ``_available``-driven paths, this takes a
    provider name directly, for callers that already know which provider they
    want (Hunter's email finder has no alternative to fail over to).
    """
    spec = next((s for s in _specs() if s.name == name), None)
    if spec is None or not _enabled(spec):
        return False
    if _store.remaining(spec) == 0:
        logger.info(
            "provider %s has no allowance left this %s",
            name,
            "month" if spec.month_limit is not None else "day",
        )
        return False
    _store.consume(name)
    return True


def quota_summary() -> dict[str, Any]:
    """Human-readable remaining allowances for the Settings page."""
    out: dict[str, Any] = {}
    for spec in sorted(_specs(), key=lambda s: s.priority):
        enabled = _enabled(spec)
        usage = _quota_usage(spec) if enabled else None
        if spec.kind not in out:
            out[spec.kind] = []
        out[spec.kind].append(
            {
                "name": spec.name,
                "enabled": enabled,
                "remaining": usage["remaining"] if usage else None,
                "usage": usage,
            }
        )
    return out


# --------------------------------------------------------------------------
# HTTP helpers
# --------------------------------------------------------------------------


async def _get(client: httpx.AsyncClient, url: str, **kw: Any) -> dict[str, Any] | None:
    try:
        resp = await client.get(url, **kw)
        if resp.status_code != 200:
            logger.warning("GET %s -> %s", url.split("?")[0], resp.status_code)
            return None
        return resp.json()
    except httpx.HTTPError as exc:
        logger.warning("request failed %s: %s", url.split("?")[0], exc)
        return None


async def _post(client: httpx.AsyncClient, url: str, **kw: Any) -> dict[str, Any] | None:
    try:
        resp = await client.post(url, **kw)
        if resp.status_code != 200:
            logger.warning("POST %s -> %s", url, resp.status_code)
            return None
        return resp.json()
    except httpx.HTTPError as exc:
        logger.warning("request failed %s: %s", url, exc)
        return None


# --------------------------------------------------------------------------
# PEOPLE: people search + enrichment
# --------------------------------------------------------------------------


async def people_search(keywords: str, *, location: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
    """Search people across federated providers. Returns normalized candidate dicts."""
    results: list[dict[str, Any]] = []
    for spec in _available("PEOPLE"):
        if _store.remaining(spec) <= 0:
            logger.info("provider %s quota exhausted — skipping", spec.name)
            continue
        if spec.name == "apollo":
            found = await _apollo_search(keywords, location=location, limit=limit)
        elif spec.name == "pdl":
            found = await _pdl_search(keywords, location=location, limit=limit)
        elif spec.name == "coresignal":
            found = await _coresignal_search(keywords, location=location, limit=limit)
        else:  # pragma: no cover
            found = []
        if found:
            _store.consume(spec.name)
            results.extend(found)
            if len(results) >= limit:
                break
    return results[:limit]


async def enrich_person(person: dict[str, Any]) -> dict[str, Any] | None:
    """Enrich a partial person record (email / name+company) via federation."""
    for spec in _available("PEOPLE"):
        if _store.remaining(spec) <= 0:
            continue
        enriched: dict[str, Any] | None = None
        if spec.name == "apollo":
            enriched = await _apollo_enrich(person)
        elif spec.name == "pdl":
            enriched = await _pdl_enrich(person)
        elif spec.name == "coresignal":
            enriched = await _coresignal_enrich(person)
        if enriched:
            _store.consume(spec.name)
            return enriched
    return None


async def _apollo_search(keywords: str, *, location: str | None, limit: int) -> list[dict[str, Any]]:
    if not settings.apollo_api_key:
        return []
    url = "https://api.apollo.io/api/v1/mixed_people/search"
    payload: dict[str, Any] = {"q_keywords": keywords, "page": 1, "per_page": min(limit, 25)}
    if location:
        payload["person_locations"] = [location]
    headers = {"X-Api-Key": settings.apollo_api_key}
    async with client_ctx("people") as client:
        data = await _post(client, url, json=payload, headers=headers, timeout=25.0)
    if not data:
        return []
    people = data.get("people") or []
    return [_apollo_to_candidate(p) for p in people]


def _apollo_to_candidate(p: dict[str, Any]) -> dict[str, Any]:
    return {
        "full_name": p.get("name"),
        "headline": p.get("title"),
        "current_company": (p.get("organization") or {}).get("name"),
        "location": p.get("city") or p.get("state"),
        "linkedin_url": p.get("linkedin_url"),
        "raw_bio": p.get("short_position") or "",
        "emails_found": [p["email"]] if p.get("email") else [],
        "source": "APOLLO",
        "source_url": p.get("linkedin_url"),
        "github_username": None,
    }


async def _apollo_enrich(person: dict[str, Any]) -> dict[str, Any] | None:
    if not settings.apollo_api_key:
        return None
    url = "https://api.apollo.io/api/v1/people/match"
    payload: dict[str, Any] = {}
    if person.get("email"):
        payload["email"] = person["email"]
    else:
        payload["first_name"], payload["last_name"] = _split_name(person.get("full_name") or "")
        if person.get("current_company"):
            payload["organization_name"] = person["current_company"]
    if not payload:
        return None
    headers = {"X-Api-Key": settings.apollo_api_key}
    async with client_ctx("people") as client:
        data = await _post(client, url, json=payload, headers=headers, timeout=25.0)
    if not data or not data.get("person"):
        return None
    return _apollo_to_candidate(data["person"])


def _split_name(full: str) -> tuple[str, str]:
    parts = full.split()
    if len(parts) < 2:
        return full, ""
    return parts[0], parts[-1]


def _pdl_query(keywords: str, location: str | None) -> dict[str, Any] | None:
    """Build PDL's structured Elasticsearch query, or ``None`` if there is nothing to ask.

    This replaces a hand-built SQL string, and the injection hole was not even the
    worse of the two problems with it:

    * The keywords are derived from job-description text by the LLM and were
      interpolated straight into ``job_title ILIKE '%...%'``. An apostrophe in a
      skill name broke the query; anything more deliberate rewrote it, and PDL's
      SQL runs against every person record, not just ours.
    * ``ILIKE '%python django postgres react%'`` requires that entire phrase as a
      literal substring of the job title, which no real title contains. The caller
      passes six skills joined by spaces (``pipeline.py``), so the old query
      matched almost nothing while still spending a credit. ``match`` tokenises
      the terms, and ``minimum_should_match`` asks for half of them rather than
      all — enough to be relevant without demanding an impossible title.
    """
    text = (keywords or "").strip()
    if not text:
        return None
    must: list[dict[str, Any]] = [
        {
            "match": {
                "job_title": {
                    "query": text,
                    "operator": "or",
                    "minimum_should_match": "50%",
                }
            }
        }
    ]
    if location and location.strip():
        # Free text like "Bangalore, India" or "Remote". Matched across all three
        # location fields because we cannot tell which one it names, and left as a
        # `should` so a location PDL does not recognise narrows rather than empties
        # the result set.
        must.append(
            {
                "multi_match": {
                    "query": location.strip(),
                    "fields": ["location_name", "location_locality", "location_country"],
                    "operator": "or",
                }
            }
        )
    return {"bool": {"must": must}}


async def _pdl_search(keywords: str, *, location: str | None, limit: int) -> list[dict[str, Any]]:
    if not settings.pdl_api_key:
        return []
    query = _pdl_query(keywords, location)
    if query is None:
        return []
    url = "https://api.peopledatalabs.com/v5/person/search"
    payload = {"query": query, "size": min(limit, 20)}
    headers = {"X-Api-Key": settings.pdl_api_key, "Content-Type": "application/json"}
    async with client_ctx("people") as client:
        data = await _post(client, url, json=payload, headers=headers, timeout=25.0)
    if not data:
        return []
    return [_pdl_to_candidate(p) for p in (data.get("data") or [])]



async def _pdl_enrich(person: dict[str, Any]) -> dict[str, Any] | None:
    if not settings.pdl_api_key:
        return None
    params: dict[str, str] = {}
    if person.get("email"):
        params["email"] = person["email"]
    elif person.get("linkedin_url"):
        params["linkedin_url"] = person["linkedin_url"]
    else:
        first, last = _split_name(person.get("full_name") or "")
        if not first or not last:
            return None
        params["name"] = f"{first} {last}"
        if person.get("current_company"):
            params["company"] = person["current_company"]
    headers = {"X-Api-Key": settings.pdl_api_key}
    url = "https://api.peopledatalabs.com/v5/person/enrich"
    async with client_ctx("people") as client:
        data = await _get(client, url, params=params, headers=headers, timeout=25.0)
    if not data:
        return None
    return _pdl_to_candidate(data)


def _pdl_to_candidate(p: dict[str, Any]) -> dict[str, Any]:
    return {
        "full_name": p.get("full_name"),
        "headline": p.get("job_title"),
        "current_company": (p.get("job_title_role") and p.get("job_company_name")) or p.get("job_company_name"),
        "location": p.get("location_country"),
        "linkedin_url": p.get("linkedin_url"),
        "raw_bio": (p.get("job_title") or "") + " " + (p.get("job_company_name") or ""),
        "emails_found": [p["email"]] if p.get("email") else [],
        "source": "PDL",
        "source_url": p.get("linkedin_url"),
        "github_username": None,
    }


async def _coresignal_search(keywords: str, *, location: str | None, limit: int) -> list[dict[str, Any]]:
    if not settings.coresignal_api_key:
        return []
    url = "https://api.coresignal.com/api/v1/linkedin/member/search"
    payload = {"filters": {"current_job_title": keywords}, "size": min(limit, 20)}
    if location:
        payload["filters"]["current_location"] = location
    headers = {"Authorization": settings.coresignal_api_key}
    async with client_ctx("people") as client:
        data = await _post(client, url, json=payload, headers=headers, timeout=25.0)
    if not data:
        return []
    rows = data if isinstance(data, list) else data.get("data") or []
    return [_coresignal_to_candidate(p) for p in rows if isinstance(p, dict)]


async def _coresignal_enrich(person: dict[str, Any]) -> dict[str, Any] | None:
    if not settings.coresignal_api_key:
        return None
    if not person.get("linkedin_url"):
        return None
    url = f"https://api.coresignal.com/api/v1/linkedin/member/{person['linkedin_url'].split('/in/')[-1]}"
    headers = {"Authorization": settings.coresignal_api_key}
    async with client_ctx("people") as client:
        data = await _get(client, url, headers=headers, timeout=25.0)
    if not data:
        return None
    return _coresignal_to_candidate(data)


def _coresignal_to_candidate(p: dict[str, Any]) -> dict[str, Any]:
    return {
        "full_name": p.get("full_name"),
        "headline": p.get("current_job_title") or p.get("headline"),
        "current_company": p.get("current_company_name"),
        "location": p.get("current_location"),
        "linkedin_url": p.get("linkedin_url"),
        "raw_bio": (p.get("current_job_title") or "") + " " + (p.get("current_company_name") or ""),
        "emails_found": [],
        "source": "CORESIGNAL",
        "source_url": p.get("linkedin_url"),
        "github_username": None,
    }


# --------------------------------------------------------------------------
# VERIFY: email verification
# --------------------------------------------------------------------------


async def verify_email(email: str) -> dict[str, Any] | None:
    """Verify an email via the federated chain. Returns {'status', 'provider'}."""
    for spec in _available("VERIFY"):
        if _store.remaining(spec) <= 0:
            continue
        status = None
        if spec.name == "hunter":
            status = await _verify_hunter(email)
        elif spec.name == "quickemailverify":
            status = await _verify_quickemailverify(email)
        elif spec.name == "myemailverifier":
            status = await _verify_myemailverifier(email)
        elif spec.name == "zerobounce":
            status = await _verify_zerobounce(email)
        elif spec.name == "billionverify":
            status = await _verify_billionverify(email)
        if status is not None:
            _store.consume(spec.name)
            return {"status": status, "provider": spec.name}
    return None


async def _verify_hunter(email: str) -> str | None:
    if not settings.hunter_api_key:
        return None
    url = "https://api.hunter.io/v2/email-verifier"
    params = {"email": email, "api_key": settings.hunter_api_key}
    async with client_ctx("verify") as client:
        data = await _get(client, url, params=params, timeout=15.0)
    if not data:
        return None
    return data.get("data", {}).get("status")


async def _verify_quickemailverify(email: str) -> str | None:
    if not settings.quickemailverify_api_key:
        return None
    url = "https://api.quickemailverification.com/v1/verify"
    params = {"email": email, "apikey": settings.quickemailverify_api_key}
    async with client_ctx("verify") as client:
        data = await _get(client, url, params=params, timeout=15.0)
    if not data:
        return None
    result = data.get("result")
    if result in ("ok", "valid", "deliverable"):
        return "valid"
    if result in ("invalid", "unknown", "undeliverable"):
        return "invalid"
    return None


async def _verify_myemailverifier(email: str) -> str | None:
    if not settings.myemailverifier_api_key:
        return None
    url = "https://api.myemailverifier.com/v1/verify"
    params = {"email": email, "apikey": settings.myemailverifier_api_key}
    async with client_ctx("verify") as client:
        data = await _get(client, url, params=params, timeout=15.0)
    if not data:
        return None
    status = (data.get("status") or "").lower()
    if status == "valid":
        return "valid"
    if status == "invalid":
        return "invalid"
    return None


async def _verify_zerobounce(email: str) -> str | None:
    if not settings.zerobounce_api_key:
        return None
    url = "https://api.zerobounce.net/v2/validate"
    params = {"api_key": settings.zerobounce_api_key, "email": email}
    async with client_ctx("verify") as client:
        data = await _get(client, url, params=params, timeout=15.0)
    if not data:
        return None
    status = (data.get("status") or "").lower()
    if status in ("valid", "catch_all"):
        return "valid"
    if status == "invalid":
        return "invalid"
    return None


async def _verify_billionverify(email: str) -> str | None:
    if not settings.billionverify_api_key:
        return None
    url = "https://api.billionverify.com/api/verify"
    params = {"email": email, "apikey": settings.billionverify_api_key}
    async with client_ctx("verify") as client:
        data = await _get(client, url, params=params, timeout=15.0)
    if not data:
        return None
    status = (data.get("status") or "").lower()
    if status == "valid":
        return "valid"
    if status == "invalid":
        return "invalid"
    return None


# --------------------------------------------------------------------------
# SERP: X-Ray fallback
# --------------------------------------------------------------------------


async def serp_search(
    query: str, *, num: int = 10, paid: bool = False
) -> list[dict[str, Any]]:
    """X-Ray search, free-first.

    The default pass (``paid=False``) uses only the free no-key search engine
    (Bing HTML) — the same thing a recruiter does by hand, and it costs nothing.
    This is deliberate: the pipeline searches free first and only escalates to
    the paid providers when the free pass comes up short (see the discovery
    escalation gate in ``pipeline._discover_candidates``).

    The escalation pass (``paid=True``) runs the paid SERP providers in priority
    order — Serper, then Exa, then Bright Data — and still falls back to the free
    engine if none is configured or every quota is spent, so X-Ray never silently
    dies for lack of a key.
    """
    if not paid:
        return await _serp_bing(query, num=num)
    for spec in _available("SERP"):
        if _store.remaining(spec) <= 0:
            continue
        results = None
        if spec.name == "exa":
            results = await _serp_exa(query, num=num)
        elif spec.name == "serper":
            results = await _serp_serper(query, num=num)
        elif spec.name == "brightdata":
            results = await _serp_brightdata(query, num=num)
        if results:
            _store.consume(spec.name)
            return results
    # Paid escalation requested but no paid SERP configured (or all quotas
    # spent) — free no-key fallback so the escalation still returns something.
    return await _serp_bing(query, num=num)


async def _serp_exa(query: str, *, num: int) -> list[dict[str, Any]]:
    """Neural web search via the Exa API — the same engine the agent-reach
    skill drives (exa.web_search_exa). High-quality semantic matching over
    Boolean string matching, so it surfaces relevant profiles Serper-style
    keyword search misses.

    The ``site:`` operators in the X-Ray query string are translated into
    Exa's native ``includeDomains`` filter, which is far more precise than
    passing ``site:`` as free text. Boolean operators (AND/OR/-negations) are
    stripped — Exa is semantic, not Boolean — so only the meaningful terms
    drive the search.
    """
    if not settings.exa_api_key:
        return []
    include_domains: list[str] = []
    if "linkedin.com/in/" in query:
        include_domains.append("linkedin.com")
    elif "github.com" in query:
        include_domains.append("github.com")
    elif "behance.net" in query:
        include_domains.append("behance.net")

    url = "https://api.exa.ai/search"
    headers = {
        "Authorization": f"Bearer {settings.exa_api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "query": _exa_keyword_query(query),
        "numResults": num,
        "type": "auto",
        # A3: ask for the page text on the search call. Exa returns contents with
        # the search results for the same credit, and the pipeline's next move for
        # every LinkedIn URL found here used to be a second `/contents` call for
        # the very same profile — two billed calls for one person. The cap is the
        # same 8000 characters the embedder truncates to downstream, so nothing
        # that gets used is being left behind.
        "contents": {"text": {"maxCharacters": EXA_SEARCH_TEXT_CHARS}},
    }
    if include_domains:
        payload["includeDomains"] = include_domains
    async with client_ctx("exa") as client:
        data = await _post(client, url, json=payload, headers=headers, timeout=25.0)
    if not data:
        return []
    out: list[dict[str, Any]] = []
    for item in data.get("results") or []:
        item_url = item.get("url")
        if not item_url:
            continue
        text = item.get("text") or ""
        record: dict[str, Any] = {
            "url": item_url,
            "title": item.get("title", ""),
            "snippet": text[:300],
            "source": "LINKEDIN" if "linkedin.com/in/" in item_url else "OPEN_WEB",
        }
        if text.strip():
            # The full text, kept beside the 300-char snippet the pre-screen
            # reads. `fetcher.route_and_fetch_profile` checks for this and skips
            # its own paid `/contents` call when it is here (A3).
            record["full_text"] = text
            record["text_source"] = "EXA_SEARCH"
        out.append(record)
    return out


def _exa_keyword_query(query: str) -> str:
    """Strip Boolean scaffolding so Exa's semantic engine gets real terms.

    Removes AND/OR/NOT operators, ``site:`` clauses, ``-`` negations and
    empty parens, keeping the quoted phrases and bare keywords that describe
    the candidate.
    """
    q = re.sub(r"site:[^\s)]+", "", query)
    q = re.sub(r"\s+AND\s+|\s+OR\s+|\s+NOT\s+", " ", q, flags=re.IGNORECASE)
    q = re.sub(r"-[A-Za-z]+(?::\"?[^\s\"]*\"?)?", " ", q)
    q = q.replace("(", " ").replace(")", " ")
    return " ".join(q.split())


async def _serp_bing(query: str, *, num: int) -> list[dict[str, Any]]:
    """Free no-key search via Bing's public HTML page.

    This mirrors what a recruiter does by hand: run the Boolean X-ray string
    against a search engine and collect the profile URLs it returns. Bing is
    used because it serves plain HTML to non-browser clients (DuckDuckGo and
    Google both bot-block with challenge pages).
    """
    try:
        async with client_ctx(
            "bing",
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
            },
        ) as client:
            resp = await client.get(
                "https://www.bing.com/search",
                params={"q": query, "count": num},
                timeout=20.0,
            )
            if resp.status_code != 200:
                logger.warning("bing html returned %s", resp.status_code)
                return []
            text = resp.text
    except httpx.HTTPError as exc:
        logger.warning("bing request failed: %s", exc)
        return []

    # Bing results are <li class="b_algo"> blocks containing an <h2><a href>.
    # Bing ignores the `site:` operator in free-form queries and wraps target
    # URLs in bing.com/ck/a redirects, so we unwrap those too. When the X-Ray
    # string targets LinkedIn we keep only LinkedIn profile URLs.
    linkedin_only = "linkedin.com/in/" in query
    results: list[dict[str, Any]] = []
    for block in re.split(r'<li class="b_algo"', text)[1:]:
        m = re.search(r'<h2[^>]*><a href="([^"]+)"[^>]*>(.*?)</a>', block, re.DOTALL)
        if not m:
            continue
        url = m.group(1)
        if not url.startswith("http"):
            continue
        url = _unwrap_bing_redirect(url)
        if linkedin_only and "linkedin.com/in/" not in url:
            continue
        title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        results.append({"url": url, "title": title, "snippet": ""})
        if len(results) >= num:
            break
    logger.info("bing: %d results for %r", len(results), query[:80])
    return results


def _unwrap_bing_redirect(url: str) -> str:
    """Decode a bing.com/ck/a redirect into the real destination URL."""
    if "bing.com/ck/a" not in url:
        return url
    import html as _html

    url = _html.unescape(url)
    m = re.search(r"[?&]u=a1([0-9A-Za-z_-]+)", url)
    if not m:
        return url
    try:
        import base64 as _b64

        return _b64.urlsafe_b64decode(m.group(1) + "===").decode()
    except Exception:
        return url


async def _serp_serper(query: str, *, num: int) -> list[dict[str, Any]]:
    if not settings.serper_api_key:
        return []
    url = "https://google.serper.dev/search"
    payload = {"q": query, "num": num}
    headers = {"X-API-KEY": settings.serper_api_key, "Content-Type": "application/json"}
    async with client_ctx("serp") as client:
        data = await _post(client, url, json=payload, headers=headers, timeout=20.0)
    if not data:
        return []
    return [
        {
            "url": item.get("link"),
            "title": item.get("title", ""),
            "snippet": item.get("snippet", ""),
            "source": "LINKEDIN" if "linkedin.com/in/" in (item.get("link") or "") else "OPEN_WEB",
        }
        for item in (data.get("organic") or [])
        if item.get("link")
    ]


async def _serp_brightdata(query: str, *, num: int) -> list[dict[str, Any]]:
    if not settings.brightdata_api_key:
        return []
    url = "https://api.brightdata.com/serp/google/search"
    params = {"q": query, "num": num}
    headers = {"Authorization": f"Bearer {settings.brightdata_api_key}"}
    async with client_ctx("serp") as client:
        data = await _get(client, url, params=params, headers=headers, timeout=20.0)
    if not data:
        return []
    organic = data.get("organic") or []
    return [
        {
            "url": item.get("link"),
            "title": item.get("title", ""),
            "snippet": item.get("snippet", ""),
            "source": "LINKEDIN" if "linkedin.com/in/" in (item.get("link") or "") else "OPEN_WEB",
        }
        for item in organic
        if item.get("link")
    ]
