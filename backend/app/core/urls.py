"""Canonical forms for profile URLs, and the identity key derived from them.

Two bugs share a root cause here, and both cost real money.

The same LinkedIn profile arrives from search engines as at least four different
strings — ``/in/jane-doe``, ``/in/jane-doe/``, ``/in/jane-doe?originalSubdomain=in``,
and with or without ``www.``. Deduping on the exact string (the old
``_dedupe_records``) treats those as four people: four profile fetches, four
enrichment waterfalls, four verifier credits, four rows.

And when a candidate has no LinkedIn URL at all, the old upsert matched on
``full_name == X AND github_url IS NULL`` — "any profile with this name and no
GitHub". Two different people called Rahul Sharma merged into one record, each
overwriting the other's bio.

The fix for both is a single canonical string per profile, and an explicit
identity key that is only allowed to merge two records when something genuinely
unique matches. A name is not unique and never acts as one here.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

# Tracking and locale parameters that vary per search result while pointing at
# the same profile. The canonical form drops the query string entirely, so this
# list is documentation rather than logic — it records what we observed.
_NOISE_PARAMS = ("originalsubdomain", "trk", "utm_source", "utm_medium", "utm_campaign")

_LINKEDIN_SLUG_RE = re.compile(r"linkedin\.com/in/([^/?#]+)", re.IGNORECASE)
_GITHUB_USER_RE = re.compile(r"github\.com/([A-Za-z0-9\-]+)", re.IGNORECASE)

# Hosts that redirect all http traffic to https, so the scheme carries no
# information and only splits one profile into two strings. Not applied
# generally: `http://` and `https://` on an arbitrary host can be different
# services, and a local endpoint on plain http is legitimate.
_HTTPS_ONLY_HOSTS = ("linkedin.com", "github.com")

# LinkedIn serves the same profile from a regional subdomain depending on where
# the search engine that found it was answering from: `in.linkedin.com/in/x`,
# `uk.linkedin.com/in/x` and `linkedin.com/in/x` are one person. Indian-market
# X-Ray searches return the `in.` form constantly, so leaving these distinct
# meant one candidate arriving as two URLs, and a second paid profile fetch for
# somebody already fetched. Collapsed to the bare domain. Not generalised to
# other hosts: `gist.github.com` is genuinely not `github.com`.
_LINKEDIN_HOST_RE = re.compile(r"^[a-z]{2,3}\.linkedin\.com$")


def canonical_url(raw: str | None) -> str | None:
    """Reduce a URL to one form per resource, or ``None`` if there isn't one.

    Lowercases the scheme and host, strips ``www.``, drops the query string and
    fragment, and removes the trailing slash. Deliberately keeps path case: most
    hosts treat paths as case-sensitive, and LinkedIn slugs arrive lowercase
    already. LinkedIn and GitHub get their path lowercased too, since those two
    are known case-insensitive and are the only ones we key identity off.
    """
    if not raw:
        return None
    text = raw.strip()
    if not text:
        return None
    if "//" not in text:
        # Bare "linkedin.com/in/jane-doe" — urlsplit would read it as a path.
        text = f"https://{text}"
    parts = urlsplit(text)
    host = (parts.hostname or "").lower()
    if not host:
        return None
    host = host.removeprefix("www.")
    if _LINKEDIN_HOST_RE.match(host):
        host = "linkedin.com"
    path = parts.path.rstrip("/")
    scheme = parts.scheme.lower() or "https"
    if host.endswith(_HTTPS_ONLY_HOSTS):
        path = path.lower()
        scheme = "https"
    if parts.port and parts.port not in (80, 443):
        host = f"{host}:{parts.port}"
    return urlunsplit((scheme, host, path, "", ""))



def linkedin_slug(raw: str | None) -> str | None:
    """The profile slug from any LinkedIn URL shape, lowercased."""
    if not raw:
        return None
    match = _LINKEDIN_SLUG_RE.search(raw)
    return match.group(1).lower() if match else None


# LinkedIn paths that are content, not people: a post, an article, a job ad, a
# company or school page, a feed activity. A search engine returns these mixed in
# with real ``/in/<slug>`` profiles, and without this filter one of them (e.g.
# "Mrinal K.'s Post", whose "location" was the entire post body) would be
# ingested as if it were a candidate — polluting the pool and, when the body
# overran a column, crashing the whole run. Matched on the host being LinkedIn
# and the first path segment being one of these section prefixes.
_LINKEDIN_NON_PROFILE_SEGMENTS = frozenset(
    {"posts", "feed", "pulse", "jobs", "company", "school", "showcase", "learning", "groups", "events"}
)


def is_linkedin_non_profile(raw: str | None) -> bool:
    """True for a LinkedIn URL that is content (post/job/company), not a person.

    A real candidate lives at ``linkedin.com/in/<slug>``. Anything else on
    LinkedIn — a post, article, job ad or company page — is not a person and must
    not enter the candidate pipeline. Non-LinkedIn URLs return False (this is not
    the place that decides whether an open-web URL is a profile).
    """
    canonical = canonical_url(raw)
    if not canonical:
        return False
    parts = urlsplit(canonical)
    host = (parts.hostname or "").lower().removeprefix("www.")
    if _LINKEDIN_HOST_RE.match(host):
        host = "linkedin.com"
    if host != "linkedin.com":
        return False
    segments = [s for s in parts.path.split("/") if s]
    if not segments:
        return False
    return segments[0].lower() in _LINKEDIN_NON_PROFILE_SEGMENTS


def github_username(raw: str | None) -> str | None:
    """The username from any GitHub profile URL, lowercased.

    Repository URLs would also match the pattern, so this rejects anything with
    a further path segment — ``github.com/jane/project`` is not an identity.
    """
    if not raw:
        return None
    canonical = canonical_url(raw)
    if not canonical:
        return None
    match = _GITHUB_USER_RE.search(canonical)
    if not match:
        return None
    remainder = canonical.split(match.group(0), 1)[-1].strip("/")
    if remainder:
        return None
    return match.group(1).lower()


def dedupe_keys(candidate: dict[str, object]) -> list[str]:
    """Every identity key this candidate could be stored under, strongest first.

    All of them matter, not just the strongest. A person first seen on GitHub is
    stored as ``gh:rahuls``; found again next week with a LinkedIn URL attached,
    their strongest key is now ``li:rahul-sharma``, which matches nothing — so
    looking up only the strongest key would insert a second row for someone
    already in the pool. The caller searches each of these in turn.

    Priority is by how uniquely each field identifies one human:

    1. ``li:<slug>`` — a LinkedIn slug is one person by construction.
    2. ``gh:<username>`` — likewise for a GitHub account.
    3. ``em:<address>`` — one mailbox.

    An empty list is the important case: the candidate has nothing unique, so the
    caller must insert a new row rather than search for a match. The only thing
    left to match on is the name, and two people share a name often enough that
    merging on it corrupts both records.
    """
    keys: list[str] = []
    slug = linkedin_slug(_as_str(candidate.get("linkedin_url")))
    if slug:
        keys.append(f"li:{slug}")
    user = github_username(_as_str(candidate.get("github_url")))
    if user:
        keys.append(f"gh:{user}")
    emails = candidate.get("emails_found")
    if isinstance(emails, list):
        for email in emails:
            if isinstance(email, str) and "@" in email:
                keys.append(f"em:{email.strip().lower()}")
                break
    return keys


def dedupe_key(candidate: dict[str, object]) -> str | None:
    """The strongest available identity key, or ``None`` when there is none.

    This is the value stored on the row. See :func:`dedupe_keys` for why lookup
    needs the full list rather than just this one.
    """
    keys = dedupe_keys(candidate)
    return keys[0] if keys else None



def _as_str(value: object) -> str | None:
    return value if isinstance(value, str) else None
