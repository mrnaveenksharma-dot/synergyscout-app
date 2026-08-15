"""Outbound URL validation for user-supplied endpoints.

One endpoint in this app takes a URL from the caller and fetches it: the
"test model connection" probe, which exists so the user can point the app at a
local OpenAI-compatible server (Ollama, LM Studio, OmniRouter, LiteLLM). That is
a server-side request forgery primitive by construction — the backend makes a
request the caller chooses.

Blocking private addresses outright is not an option, because *that is the
feature*: the LLM lives on `localhost:11434`, or on the Docker host, or on
another machine on the home network. So this module draws the line where it
actually matters:

* **Scheme** must be `http` or `https`. Everything else (`file:`, `gopher:`,
  `ftp:`) is refused, which is where the nastier SSRF payloads live.
* **Cloud metadata and link-local addresses are always refused.** `169.254.0.0/16`
  holds the AWS/GCP/Azure instance-metadata service, the single highest-value
  SSRF target there is, and no language model has ever been served from it.
* **Embedded credentials are refused** — `http://user:pass@host` is a
  smuggling trick, never a real configuration.
* **Multicast, reserved and unspecified ranges are refused.** Nothing legitimate
  listens there either.
* Loopback and private LAN ranges are allowed, but only when
  ``allow_private_endpoints`` is true (it defaults to true, because this app is
  designed to run on the user's own machine). A hosted deployment should set
  ``KEY_TESTER_ALLOW_PRIVATE_ENDPOINTS=false``, at which point only public
  addresses are reachable.

Two supporting rules live at the call site rather than here: redirects are not
followed (otherwise an allowed host could bounce the request to a refused one),
and response bodies are never echoed back to the caller (a blind probe is far
less useful than one that returns what it saw).
"""

from __future__ import annotations

import ipaddress
import logging
import socket
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)

ALLOWED_SCHEMES = frozenset({"http", "https"})


class UnsafeUrlError(ValueError):
    """Raised when a caller-supplied URL must not be fetched."""


def _classify(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> str | None:
    """Return a refusal reason for this address, or ``None`` if it is fine.

    Order matters twice over. ``link_local`` comes first because it is refused
    regardless of the ``allow_private_endpoints`` setting. And loopback is
    checked *before* ``is_reserved``, because Python considers IPv6 ``::1``
    reserved (it falls inside ``::/8``) — without that early return, the one
    address a local LLM is most likely to listen on would be rejected.
    """
    if ip.is_link_local:
        return "link-local address (this is where cloud instance metadata lives)"
    # IPv6-mapped IPv4 (::ffff:169.254.169.254) would otherwise slip past every
    # check here, which only looks at the IPv6 properties.
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        return _classify(mapped)
    if ip.is_loopback:
        return None
    if ip.is_multicast:
        return "multicast address"
    if ip.is_reserved:
        return "reserved address"
    if ip.is_unspecified:
        return "unspecified address"
    return None


def _resolve(host: str, port: int) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """Resolve a hostname to every address it points at.

    Every resolved address is checked, not just the first: a host with one public
    and one link-local address must not be reachable just because the public one
    was returned first.

    An unresolvable host returns an empty list rather than raising. Being unable
    to resolve it also means being unable to reach it, so there is nothing to
    protect against — and failing closed here would mean an offline machine
    could not even reject the URL for the right reason.
    """
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError, ValueError):
        return []
    addresses = []
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        try:
            addresses.append(ipaddress.ip_address(sockaddr[0]))
        except ValueError:
            continue
    return addresses


def validate_outbound_url(raw_url: str, *, allow_private: bool = True) -> str:
    """Check a caller-supplied URL and return it normalised.

    Raises :class:`UnsafeUrlError` with a message safe to show the user — it says
    what is wrong with their URL and nothing about what the server can see.
    """
    url = (raw_url or "").strip()
    if not url:
        raise UnsafeUrlError("Enter a URL first")

    parts = urlsplit(url)
    if parts.scheme.lower() not in ALLOWED_SCHEMES:
        raise UnsafeUrlError(
            f"Only http and https URLs are allowed (got '{parts.scheme or 'no scheme'}')"
        )
    if parts.username or parts.password:
        raise UnsafeUrlError("Remove the username/password from the URL")

    host = parts.hostname
    if not host:
        raise UnsafeUrlError("The URL has no host")

    try:
        port = parts.port or (443 if parts.scheme.lower() == "https" else 80)
    except ValueError as exc:  # out-of-range port, e.g. :99999
        raise UnsafeUrlError("The URL has an invalid port") from exc

    # A literal IP needs no DNS lookup; a hostname needs every address checked.
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    addresses = [literal] if literal is not None else _resolve(host, port)

    for ip in addresses:
        reason = _classify(ip)
        if reason is not None:
            raise UnsafeUrlError(f"Refusing to connect to {ip} — {reason}")
        if not allow_private and (ip.is_loopback or ip.is_private):
            raise UnsafeUrlError(
                f"Refusing to connect to {ip} — private addresses are disabled "
                "on this deployment"
            )

    return url
