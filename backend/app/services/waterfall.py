"""Module B: Asynchronous Waterfall Contact Resolution Engine.

Order of operations (each step short-circuits on success):
  1. Regex mining on extracted text
  2. GitHub commit-header parsing (git log metadata via public events API)
  3. Hunter: company name -> domain, then name + domain -> address
  4. Domain pattern guessing + federated verification (free-tier verifier chain)
  5. (Premium fallback — Apollo/Lusha — reserved for high-fit candidates)

Compliance: no raw port-25 SMTP probes; no leak/breach databases.

**On confidence numbers.** Every value returned from here is shown to the user as
a percentage and, above 0.9, sets ``is_verified`` on the stored contact — which
the dashboard counts as a "verified contact" and outreach will trust when it
decides whether to send. So a number here has to mean something. The rule is that
confidence tracks *evidence that this mailbox accepts mail*, and nothing else:

* A mailbox that a verifier confirmed as deliverable is high confidence.
* An address a human wrote in their own profile is good evidence, but nobody
  checked that it still works.
* A guessed address on a catch-all domain is the weakest case there is — the
  domain accepts every address, so "it accepted this one" proves nothing.
* A Gravatar is not verification at all. It says an account was once registered
  with that address on a third-party avatar service, possibly years ago; it says
  nothing about deliverability today. It is kept as a small signal and as an
  avatar, and deliberately cannot on its own push a contact over the
  ``is_verified`` line.
"""

import hashlib
import logging
import re
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.http import client_ctx
from app.services import hunter
from app.services.providers import verify_email

logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")

#: The bar for ``is_verified`` on a stored contact. Only a verifier saying
#: "deliverable" clears it. Kept here, next to the numbers it governs, so the two
#: cannot drift apart.
VERIFIED_THRESHOLD = 0.9

#: Confidence by kind of evidence. Named rather than inline so the ordering is
#: visible and arguable in one place.
CONF_VERIFIED_DELIVERABLE = 0.95  # a verifier said the mailbox accepts mail
CONF_SELF_PUBLISHED = 0.85  # the person wrote this address in their own profile
CONF_COMMIT_HEADER = 0.80  # they committed with it; may be stale
CONF_CATCH_ALL = 0.45  # domain accepts everything; this mailbox is unproven
CONF_UNCHECKED = 0.50  # plausible, nothing confirmed it
GRAVATAR_BONUS = 0.05  # an account once existed at this address


class WaterfallEnricher:
    def __init__(self, hunter_api_key: str | None):
        self.hunter_api_key = hunter_api_key or ""

    async def execute_waterfall(
        self,
        bio_text: str | None,
        github_username: str | None,
        full_name: str,
        company_domain: str | None,
        company_name: str | None = None,
    ) -> dict[str, Any]:
        """Run the full waterfall. Returns a resolution result dict.

        ``company_name`` is the employer as written on the profile. It is used to
        look the real website domain up through Hunter; ``company_domain`` is the
        caller's own guess, kept as a fallback for when that lookup fails or the
        Hunter allowance is spent.
        """
        # Contact discovery master switch. When off, we never try to find or
        # verify an email — outreach happens on LinkedIn via the extension — so
        # we short-circuit here and every candidate comes back UNRESOLVED.
        if not get_settings().contact_discovery_enabled:
            return self._unresolved()

        # Step 1: Regex Extraction from extracted text
        regex_email = self._extract_regex_email(bio_text)
        if regex_email:
            return await self._resolve(
                regex_email,
                "REGEX",
                CONF_SELF_PUBLISHED,
                "the candidate published this address on their own profile",
            )

        # Step 2: GitHub commit mining
        if github_username:
            gh_email = await self._extract_github_email(github_username)
            if gh_email:
                return await self._resolve(
                    gh_email,
                    "GITHUB_COMMIT",
                    CONF_COMMIT_HEADER,
                    "taken from a public commit header; may be an old address",
                )

        # Step 3: Hunter's own email finder, which knows each company's real
        # address pattern. Preferred over guessing because a wrong guess costs a
        # verification credit to disprove.
        domain = await self._resolve_domain(company_name, company_domain)
        if domain and full_name:
            found = await hunter.find_email(full_name, domain)
            if found:
                return self._score_hunter_result(found)

            # Step 4: pattern guess, checked against the free verifier chain.
            guessed = await self._guess_and_verify_hunter(full_name, domain)
            if guessed:
                return await self._score_guess(*guessed)

        return self._unresolved()

    @staticmethod
    def _unresolved() -> dict[str, Any]:
        return {
            "status": "UNRESOLVED",
            "email": None,
            "confidence": 0.0,
            "verified": False,
            "evidence": "no contact address found",
        }

    async def _resolve_domain(
        self, company_name: str | None, fallback: str | None
    ) -> str | None:
        """Prefer the domain Hunter actually knows over the caller's guess."""
        looked_up = await hunter.find_company_domain(company_name)
        return looked_up or fallback

    def _score_hunter_result(self, found: dict[str, Any]) -> dict[str, Any]:
        """Turn Hunter's 0-100 score into the 0-1 confidence the app uses.

        Hunter's score reflects how sure it is about the *pattern*; its separate
        verification result reflects whether the mailbox answered. Only the
        second one clears the verified bar. An unverified result is capped well
        below it no matter how high the score, because knowing a company writes
        addresses as ``first.last@`` does not establish that *this* person has a
        mailbox there — they may have left, or never had one.
        """
        score = max(0, min(100, found.get("score") or 0)) / 100
        if found.get("verified"):
            confidence = CONF_VERIFIED_DELIVERABLE
            evidence = "Hunter found this address and confirmed it accepts mail"
            verified = True
        else:
            confidence = min(0.75, CONF_UNCHECKED + score * 0.25)
            evidence = (
                f"Hunter knows this company's address pattern (score {int(score * 100)}), "
                "but nothing confirmed this mailbox"
            )
            verified = False
        return {
            "status": "RESOLVED",
            "email": found["email"],
            "source_method": "HUNTER_FINDER",
            "confidence": round(confidence, 2),
            "verified": verified,
            "evidence": evidence,
            "gravatar_url": None,
        }

    async def _score_guess(self, email: str, verifier_status: str) -> dict[str, Any]:
        """Score a guessed address by what the verifier actually said.

        The distinction this draws is the whole point. ``valid`` means a verifier
        confirmed the mailbox. ``accept_all`` means the domain is a catch-all: it
        accepts mail addressed to anything, so it accepted a guess too. Treating
        those as the same answer — which is what the code did — meant every
        employee of every catch-all domain was reported as a confident, verified
        contact, and outreach to most of those addresses goes nowhere. The result
        is still returned, because a plausible address beats none, but at a
        confidence that says plainly it is a guess.
        """
        if verifier_status == "valid":
            return {
                "status": "RESOLVED",
                "email": email,
                "source_method": "HUNTER_PATTERN",
                "confidence": CONF_VERIFIED_DELIVERABLE,
                "verified": True,
                "evidence": "guessed from the company pattern and confirmed deliverable",
                "gravatar_url": None,
            }
        return {
            "status": "RESOLVED",
            "email": email,
            "source_method": "HUNTER_PATTERN",
            "confidence": CONF_CATCH_ALL,
            "verified": False,
            "evidence": (
                "guessed from the company pattern; the domain accepts all mail, "
                "so this address is unconfirmed"
            ),
            "gravatar_url": None,
        }

    def _extract_regex_email(self, text: str | None) -> str | None:
        if not text:
            return None
        match = EMAIL_RE.search(text)
        return match.group(0) if match else None

    async def _extract_github_email(self, username: str) -> str | None:
        """Parse public push events for author emails (commit headers)."""
        url = f"https://api.github.com/users/{username}/events/public"
        async with client_ctx("github") as client:
            try:
                res = await client.get(
                    url, headers={"User-Agent": "SynergyScoutBot"}, timeout=15.0
                )
            except httpx.HTTPError as exc:
                logger.warning("github events failed: %s", exc)
                return None
            if res.status_code != 200:
                return None
            try:
                events = res.json()
            except ValueError:
                logger.warning("github events returned a non-JSON body")
                return None
        if not isinstance(events, list):
            return None
        for event in events:
            if not isinstance(event, dict) or event.get("type") != "PushEvent":
                continue
            commits = event.get("payload", {}).get("commits", [])
            for commit in commits:
                email = commit.get("author", {}).get("email")
                if email and "noreply" not in email and EMAIL_RE.match(email):
                    return email
        return None

    async def _guess_and_verify_hunter(
        self, full_name: str, domain: str
    ) -> tuple[str, str] | None:
        """Guess first.last@domain and verify via the federated verifier chain.

        Returns ``(email, verifier_status)`` so the caller can tell a confirmed
        mailbox from a catch-all domain that accepts anything. Returning just the
        address threw that distinction away at the one point where it was known.

        Falls back across free-tier verifiers (Hunter → QuickEmailVerification →
        MyEmailVerifier → ZeroBounce → BillionVerify) when quotas run out.
        """
        name_parts = full_name.lower().split()
        if len(name_parts) < 2:
            return None
        candidate_email = f"{name_parts[0]}.{name_parts[-1]}@{domain}"

        result = await verify_email(candidate_email)
        status = (result or {}).get("status")
        if status in ("valid", "accept_all"):
            return candidate_email, status
        return None

    async def _resolve(
        self, email: str, method: str, base_confidence: float, evidence: str
    ) -> dict[str, Any]:
        """Package an address found without a deliverability check.

        A Gravatar lookup runs because it is free and an avatar is worth having,
        but it adds only a small bump and the total is held below
        :data:`VERIFIED_THRESHOLD`. The old code set 0.95 on a Gravatar hit and
        0.80 otherwise, which meant "somebody registered this address with an
        avatar service at some point" was recorded as a verified, deliverable
        contact — the strongest claim the app can make, from evidence that says
        nothing about whether mail sent there arrives.
        """
        gravatar_url = await self._gravatar_url(email)
        confidence = base_confidence + (GRAVATAR_BONUS if gravatar_url else 0.0)
        confidence = min(confidence, VERIFIED_THRESHOLD - 0.01)
        if gravatar_url:
            evidence = f"{evidence}; an avatar account exists for it"
        return {
            "status": "RESOLVED",
            "email": email,
            "source_method": method,
            "confidence": round(confidence, 2),
            "verified": False,
            "evidence": evidence,
            "gravatar_url": gravatar_url,
        }

    async def _gravatar_url(self, email: str) -> str | None:
        """Return the Gravatar URL if one exists for this address, else None."""
        email_hash = hashlib.md5(email.lower().strip().encode("utf-8")).hexdigest()
        url = f"https://www.gravatar.com/avatar/{email_hash}?d=404"
        try:
            async with client_ctx("gravatar", follow_redirects=True) as client:
                res = await client.get(url, timeout=10.0)
        except httpx.HTTPError:
            return None
        return url if res.status_code == 200 else None
