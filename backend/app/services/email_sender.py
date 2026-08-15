"""Resend email sending — the one channel that is fully automatic (3.2).

LinkedIn can't be sent by any tool and WhatsApp's first contact needs a
pre-approved template, so email is where "the tool actually sends it" is real.

Two things this module is careful about:

* **It never sends without a verified sending identity.** Resend rejects mail
  from a domain you have not verified in its dashboard, so a missing key or a
  missing ``resend_from_email`` is reported as a clean, actionable failure
  instead of a 4xx from Resend after the fact.
* **It degrades, never crashes.** Every failure path returns a structured
  ``{ok: False, error: ...}`` so the caller writes a ``FAILED`` outreach event
  and the UI can show why, rather than a 500.

Reply-To is set to ``resend_reply_to`` when configured (common: send from
careers@company, read replies in a personal inbox), else the From address.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import get_settings
from app.services.usage import record_usage

logger = logging.getLogger(__name__)
settings = get_settings()

SEND_URL = "https://api.resend.com/emails"
TIMEOUT = httpx.Timeout(20.0)


class EmailNotConfigured(RuntimeError):
    """Raised when a send is attempted without a key or a From address."""


def email_config_error() -> str | None:
    """Return why email can't be sent yet, or None if it's ready.

    Cheap, synchronous, no network — the send flow calls this first so the UI
    can grey out the button with a reason instead of failing at send time.
    """
    if not (settings.resend_api_key or "").strip():
        return "No Resend API key configured (Settings → Resend)."
    if not (settings.resend_from_email or "").strip():
        return "No 'Send from' address configured (Settings → Resend)."
    return None


async def send_email(
    *,
    to: str,
    subject: str,
    body: str,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Send one email through Resend. Returns a structured result, never raises.

    ``{ok: True, message_id, from}`` on success;
    ``{ok: False, error}`` on any failure (unconfigured, network, HTTP, parse).
    """
    config_error = email_config_error()
    if config_error:
        return {"ok": False, "error": config_error}

    sender = (settings.resend_from_email or "").strip()
    reply_to = (settings.resend_reply_to or "").strip() or sender
    payload: dict[str, Any] = {
        "from": sender,
        "to": [to],
        "subject": subject,
        "text": body,
        "reply_to": reply_to,
    }
    headers = {"Authorization": f"Bearer {(settings.resend_api_key or '').strip()}"}

    async def _post(c: httpx.AsyncClient) -> dict[str, Any]:
        resp = await c.post(SEND_URL, json=payload, headers=headers)
        if resp.status_code in (401, 403):
            return {"ok": False, "error": "Resend rejected the API key (401/403)."}
        if resp.status_code == 422:
            # Resend's 422 body carries the real reason (unverified domain,
            # malformed address) — surface it, it's the actionable part.
            detail = _extract_error(resp)
            return {"ok": False, "error": f"Resend rejected the message: {detail}"}
        if resp.status_code >= 400:
            return {"ok": False, "error": f"Resend responded HTTP {resp.status_code}."}
        record_usage("resend")
        message_id = ""
        try:
            message_id = str(resp.json().get("id") or "")
        except ValueError:
            pass
        return {"ok": True, "message_id": message_id, "from": sender}

    try:
        if client is not None:
            return await _post(client)
        async with httpx.AsyncClient(timeout=TIMEOUT) as owned:
            return await _post(owned)
    except httpx.HTTPError as exc:
        logger.warning("resend send failed: %s", exc)
        return {"ok": False, "error": f"Could not reach Resend: {exc}"}


def _extract_error(resp: httpx.Response) -> str:
    try:
        data = resp.json()
    except ValueError:
        return resp.text[:200] if resp.text else "unknown error"
    if isinstance(data, dict):
        return str(data.get("message") or data.get("error") or data)[:200]
    return str(data)[:200]
