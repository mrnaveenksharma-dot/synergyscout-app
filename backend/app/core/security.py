"""Password hashing and session tokens.

Single-user by design: there is one password, held as a hash, and a session is a
signed cookie rather than a database row. That keeps the whole thing stateless —
no session table, no Redis dependency for login, and a backend restart does not
log you out.

Two deliberate choices:

* **Hashing is `scrypt` from the standard library.** No new dependency, and it is
  memory-hard, so it resists the GPU attacks that plain SHA-256 does not.
* **The cookie signing key is derived from the password hash**, not configured
  separately. That means one less thing to set up, and changing the password
  automatically invalidates every existing session — which is what anyone
  changing a password expects to happen.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time

SESSION_COOKIE = "synergyscout_session"

# scrypt cost. n=2**15 with r=8 needs ~32 MB per hash — slow enough to make
# guessing expensive, fast enough that login still feels instant.
_SCRYPT_N = 2**15
_SCRYPT_R = 8
_SCRYPT_P = 1
_DK_LEN = 32
_SALT_LEN = 16
# OpenSSL refuses to allocate past its own default ceiling, which these
# parameters sit exactly on top of. Without an explicit budget every call raises
# "memory limit exceeded".
_MAXMEM = 64 * 1024 * 1024

_HASH_SCHEME = "scrypt"
_TOKEN_VERSION = "v1"


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64d(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def hash_password(password: str) -> str:
    """Return a self-describing hash string: ``scrypt$n$r$p$salt$key``."""
    if not password:
        raise ValueError("password must not be empty")
    salt = secrets.token_bytes(_SALT_LEN)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_DK_LEN,
        maxmem=_MAXMEM,
    )
    return "$".join(
        [_HASH_SCHEME, str(_SCRYPT_N), str(_SCRYPT_R), str(_SCRYPT_P), _b64e(salt), _b64e(derived)]
    )


def verify_password(password: str, encoded: str) -> bool:
    """Constant-time check of ``password`` against a stored hash.

    Returns ``False`` rather than raising on a malformed hash: a corrupted
    setting should lock you out, not crash every request.
    """
    if not password or not encoded:
        return False
    try:
        scheme, n_s, r_s, p_s, salt_s, key_s = encoded.split("$")
        if scheme != _HASH_SCHEME:
            return False
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=_b64d(salt_s),
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
            dklen=len(_b64d(key_s)),
            maxmem=_MAXMEM,
        )
    except (ValueError, TypeError, MemoryError):
        return False
    return hmac.compare_digest(derived, _b64d(key_s))


def _signing_key(password_hash: str) -> bytes:
    """Derive the cookie-signing key from the password hash.

    A distinct info string keeps this key unrelated to the hash itself, so
    holding a signed cookie tells an attacker nothing about the password.
    """
    return hashlib.blake2b(
        password_hash.encode("utf-8"),
        key=b"synergyscout-session-v1",
        digest_size=32,
    ).digest()


def issue_session_token(password_hash: str, ttl_seconds: int) -> str:
    """Return a signed token of the form ``v1.<expiry-unix>.<signature>``."""
    expires_at = int(time.time()) + int(ttl_seconds)
    payload = f"{_TOKEN_VERSION}.{expires_at}"
    signature = hmac.new(_signing_key(password_hash), payload.encode(), hashlib.sha256).digest()
    return f"{payload}.{_b64e(signature)}"


def session_expiry(token: str, password_hash: str) -> int | None:
    """Return the token's expiry timestamp if it is valid, else ``None``.

    Invalid means any of: wrong shape, unknown version, bad signature, or past
    its expiry. The signature is checked before the expiry so a forged token
    cannot be distinguished from an expired one by timing.
    """
    if not token or not password_hash:
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    version, expires_s, signature_s = parts
    if version != _TOKEN_VERSION:
        return None
    payload = f"{version}.{expires_s}"
    expected = hmac.new(_signing_key(password_hash), payload.encode(), hashlib.sha256).digest()
    try:
        provided = _b64d(signature_s)
    except (ValueError, TypeError):
        return None
    if not hmac.compare_digest(expected, provided):
        return None
    try:
        expires_at = int(expires_s)
    except ValueError:
        return None
    if expires_at <= int(time.time()):
        return None
    return expires_at


def is_session_valid(token: str, password_hash: str) -> bool:
    return session_expiry(token, password_hash) is not None
