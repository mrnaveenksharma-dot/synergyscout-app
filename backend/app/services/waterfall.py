"""Module B: Asynchronous Waterfall Contact Resolution Engine.

Order of operations (each step short-circuits on success):
  1. Regex mining on extracted text
  2. GitHub commit-header parsing (git log metadata via public events API)
  3. Domain pattern guessing + federated verification (Hunter → free-tier chain)
  4. Mosint-style Gravatar / active-email check
  5. (Premium fallback — Apollo/Lusha — reserved for high-fit candidates)

Compliance: no raw port-25 SMTP probes; no leak/breach databases.
"""

import hashlib
import logging
import re
from typing import Any

import httpx

from app.services.providers import verify_email

logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")


class WaterfallEnricher:
    def __init__(self, hunter_api_key: str | None):
        self.hunter_api_key = hunter_api_key or ""

    async def execute_waterfall(
        self,
        bio_text: str | None,
        github_username: str | None,
        full_name: str,
        company_domain: str | None,
    ) -> dict[str, Any]:
        """Run the full waterfall. Returns a resolution result dict."""
        # Step 1: Regex Extraction from extracted text
        regex_email = self._extract_regex_email(bio_text)
        if regex_email:
            return await self._verify_and_score(regex_email, "REGEX")

        # Step 2: GitHub commit mining
        if github_username:
            gh_email = await self._extract_github_email(github_username)
            if gh_email:
                return await self._verify_and_score(gh_email, "GITHUB_COMMIT")

        # Step 3: Domain pattern guessing + Hunter.io verification
        if company_domain and full_name:
            guessed = await self._guess_and_verify_hunter(full_name, company_domain)
            if guessed:
                return await self._verify_and_score(guessed, "HUNTER_PATTERN")

        # Step 4: Mosint-style active check on any regex-mined email in bio
        if regex_email:
            return await self._verify_and_score(regex_email, "MOSINT")

        return {"status": "UNRESOLVED", "email": None, "confidence": 0.0}

    def _extract_regex_email(self, text: str | None) -> str | None:
        if not text:
            return None
        match = EMAIL_RE.search(text)
        return match.group(0) if match else None

    async def _extract_github_email(self, username: str) -> str | None:
        """Parse public push events for author emails (commit headers)."""
        url = f"https://api.github.com/users/{username}/events/public"
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                res = await client.get(url, headers={"User-Agent": "SynergyScoutBot"})
            except httpx.HTTPError as exc:
                logger.warning("github events failed: %s", exc)
                return None
            if res.status_code != 200:
                return None
            events = res.json()
        for event in events:
            if event.get("type") != "PushEvent":
                continue
            commits = event.get("payload", {}).get("commits", [])
            for commit in commits:
                email = commit.get("author", {}).get("email")
                if email and "noreply" not in email and EMAIL_RE.match(email):
                    return email
        return None

    async def _guess_and_verify_hunter(self, full_name: str, domain: str) -> str | None:
        """Guess first.last@domain and verify via the federated verifier chain.

        Falls back across free-tier verifiers (Hunter → QuickEmailVerification →
        MyEmailVerifier → ZeroBounce → BillionVerify) when quotas run out.
        """
        name_parts = full_name.lower().split()
        if len(name_parts) < 2:
            return None
        candidate_email = f"{name_parts[0]}.{name_parts[-1]}@{domain}"

        result = await verify_email(candidate_email)
        if result and result.get("status") in ("valid", "accept_all"):
            return candidate_email
        return None

    async def _verify_and_score(self, email: str, method: str) -> dict[str, Any]:
        """Mosint-inspired Gravatar / active-email verification."""
        email_hash = hashlib.md5(email.lower().strip().encode("utf-8")).hexdigest()
        gravatar_url = f"https://www.gravatar.com/avatar/{email_hash}?d=404"

        has_gravatar = False
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                res = await client.get(gravatar_url)
                if res.status_code == 200:
                    has_gravatar = True
            except httpx.HTTPError:
                pass

        confidence = 0.95 if has_gravatar else 0.80
        return {
            "status": "RESOLVED",
            "email": email,
            "source_method": method,
            "confidence": confidence,
            "gravatar_url": gravatar_url if has_gravatar else None,
        }
