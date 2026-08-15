"""Tests for outbound URL validation (SSRF guard on the key-tester probes).

The awkward part of this feature is that the legitimate use *is* a private
address — the whole point is pointing the app at an LLM on `localhost:11434`. So
these tests pin down both halves: local endpoints keep working, and the things
that are never a language model (cloud metadata, `file://`, credentials in the
URL) are refused.
"""

import pytest

from app.core.net import UnsafeUrlError, validate_outbound_url

# --------------------------------------------------------------------------
# The feature must keep working
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:11434/v1/models",
        "http://127.0.0.1:1234/v1/models",
        "https://api.openai.com/v1/models",
        "http://192.168.1.50:8080/v1/models",
        "http://[::1]:11434/v1/models",
    ],
)
def test_legitimate_endpoints_allowed(url):
    assert validate_outbound_url(url) == url


# --------------------------------------------------------------------------
# Always refused, private endpoints enabled or not
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254/latest/meta-data/",  # AWS/GCP/Azure metadata
        "http://169.254.170.2/v2/credentials",  # ECS task role credentials
        "http://[fe80::1]/v1/models",  # IPv6 link-local
        "http://[::ffff:169.254.169.254]/latest/",  # metadata via IPv6-mapped IPv4
        "http://0.0.0.0/v1/models",
        "http://224.0.0.1/v1/models",  # multicast
    ],
)
def test_metadata_and_link_local_always_refused(url):
    with pytest.raises(UnsafeUrlError):
        validate_outbound_url(url, allow_private=True)


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "gopher://127.0.0.1:6379/_INFO",
        "ftp://example.com/x",
        "redis://localhost:6379",
        "//example.com/v1",  # no scheme at all
    ],
)
def test_non_http_schemes_refused(url):
    with pytest.raises(UnsafeUrlError, match="http and https|no scheme"):
        validate_outbound_url(url)


def test_embedded_credentials_refused():
    with pytest.raises(UnsafeUrlError, match="username/password"):
        validate_outbound_url("http://admin:secret@localhost:11434/v1")


def test_empty_url_refused():
    with pytest.raises(UnsafeUrlError, match="Enter a URL"):
        validate_outbound_url("   ")


def test_missing_host_refused():
    with pytest.raises(UnsafeUrlError, match="no host"):
        validate_outbound_url("http:///v1/models")


def test_invalid_port_refused():
    with pytest.raises(UnsafeUrlError, match="invalid port"):
        validate_outbound_url("http://localhost:99999/v1")


# --------------------------------------------------------------------------
# Refused only when private endpoints are disabled (hosted deployment)
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:11434/v1/models",
        "http://127.0.0.1:1234/v1",
        "http://10.0.0.5:8000/v1",
        "http://192.168.1.50/v1",
        "http://172.16.0.9/v1",
    ],
)
def test_private_refused_when_disabled(url):
    with pytest.raises(UnsafeUrlError, match="private addresses are disabled"):
        validate_outbound_url(url, allow_private=False)


def test_public_still_allowed_when_private_disabled():
    url = "https://api.openai.com/v1/models"
    assert validate_outbound_url(url, allow_private=False) == url


def test_unresolvable_host_is_not_an_error(monkeypatch):
    """A host that cannot be resolved also cannot be reached, so it passes the
    guard and fails later at connect time with a clearer message."""
    import socket

    def _boom(*_args, **_kwargs):
        raise socket.gaierror("nope")

    monkeypatch.setattr(socket, "getaddrinfo", _boom)
    url = "http://does-not-exist.invalid/v1/models"
    assert validate_outbound_url(url) == url


def test_hostname_resolving_to_metadata_is_refused(monkeypatch):
    """The classic bypass: a DNS name the attacker controls pointing at
    169.254.169.254."""
    import socket

    def _fake(*_args, **_kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("169.254.169.254", 80))]

    monkeypatch.setattr(socket, "getaddrinfo", _fake)
    with pytest.raises(UnsafeUrlError, match="link-local"):
        validate_outbound_url("http://metadata.attacker.test/v1/models")


def test_every_resolved_address_is_checked(monkeypatch):
    """A host with one harmless and one forbidden address must be refused, not
    allowed because the harmless one came back first."""
    import socket

    def _fake(*_args, **_kwargs):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", 80)),
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("169.254.169.254", 80)),
        ]

    monkeypatch.setattr(socket, "getaddrinfo", _fake)
    with pytest.raises(UnsafeUrlError, match="link-local"):
        validate_outbound_url("http://dual.attacker.test/v1/models")
