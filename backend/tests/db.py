"""Test-database plumbing.

The suite needs a *real* PostgreSQL with the `vector` extension: the schema
declares a `pgvector` column, and the bugs worth testing (candidate dedupe,
filter-before-limit, vector search) are all database-level behaviours that
SQLite cannot reproduce.

Resolution order for the server to use:

1. ``TEST_DATABASE_URL`` if set — full control, used by CI.
2. ``settings.database_url`` with ``_test`` appended to the database name.
3. A local socket/TCP guess for a Homebrew PostgreSQL owned by the current
   user, which is the common macOS dev setup.

If none of those is reachable, :func:`resolve_test_dsn` returns ``None`` and the
database-backed fixtures skip rather than fail, so the pure-unit tests still run
on a machine without PostgreSQL.
"""

from __future__ import annotations

import asyncio
import getpass
import os
from urllib.parse import urlsplit, urlunsplit

ASYNCPG_PREFIX = "postgresql+asyncpg://"


def _to_plain_dsn(url: str) -> str:
    """Strip SQLAlchemy's ``+asyncpg`` driver marker for raw asyncpg use."""
    return url.replace("postgresql+asyncpg://", "postgresql://", 1)


def _to_sqlalchemy_dsn(url: str) -> str:
    if url.startswith(ASYNCPG_PREFIX):
        return url
    return url.replace("postgresql://", ASYNCPG_PREFIX, 1)


def _with_database(url: str, database: str) -> str:
    parts = urlsplit(url)
    return urlunsplit(parts._replace(path=f"/{database}"))


def _database_name(url: str) -> str:
    return urlsplit(url).path.lstrip("/") or "postgres"


def _candidate_dsns() -> list[str]:
    """Server DSNs to try, most explicit first. Database name is ignored here."""
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return [_to_plain_dsn(explicit)]

    candidates: list[str] = []
    from app.core.config import get_settings

    configured = _to_plain_dsn(get_settings().database_url)
    candidates.append(configured)

    # Homebrew PostgreSQL: the current user is a superuser and there is no
    # `postgres` role, so the configured postgres:postgres DSN fails.
    user = getpass.getuser()
    candidates.append(f"postgresql://{user}@localhost:5432/postgres")
    return candidates


async def _probe(dsn: str) -> bool:
    import asyncpg

    try:
        conn = await asyncio.wait_for(
            asyncpg.connect(_with_database(dsn, "postgres")), timeout=5
        )
    except Exception:
        return False
    try:
        available = await conn.fetchval(
            "SELECT 1 FROM pg_available_extensions WHERE name = 'vector'"
        )
        return bool(available)
    finally:
        await conn.close()


_UNPROBED = object()
_resolved: str | None | object = _UNPROBED


def resolve_test_dsn() -> str | None:
    """Return a reachable SQLAlchemy DSN for the test database, or ``None``.

    The database name always has ``_test`` appended (unless it already ends
    that way) so a misconfiguration cannot drop a real development database.
    """
    global _resolved
    if _resolved is not _UNPROBED:
        return _resolved  # type: ignore[return-value]

    _resolved = None
    for dsn in _candidate_dsns():
        if not asyncio.run(_probe(dsn)):
            continue
        name = _database_name(dsn)
        if not name.endswith("_test"):
            name = f"{name}_test"
        _resolved = _to_sqlalchemy_dsn(_with_database(dsn, name))
        break
    return _resolved  # type: ignore[return-value]


async def create_test_database(sqlalchemy_dsn: str) -> None:
    """Create the test database and the ``vector`` extension, idempotently."""
    import asyncpg

    plain = _to_plain_dsn(sqlalchemy_dsn)
    name = _database_name(plain)
    admin = await asyncpg.connect(_with_database(plain, "postgres"))
    try:
        exists = await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name)
        if not exists:
            # asyncpg cannot parameterise DDL; the name is derived from a DSN we
            # built ourselves, never from test input.
            await admin.execute(f'CREATE DATABASE "{name}"')
    finally:
        await admin.close()

    conn = await asyncpg.connect(plain)
    try:
        await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    finally:
        await conn.close()


def sibling_dsn(sqlalchemy_dsn: str, suffix: str) -> str:
    """Return the same server with ``<database>_<suffix>`` as the database.

    Used to get a scratch database that is separate from the one the rest of the
    suite shares, so a test can create and drop it without disturbing anything.
    """
    plain = _to_plain_dsn(sqlalchemy_dsn)
    return _to_sqlalchemy_dsn(_with_database(plain, f"{_database_name(plain)}_{suffix}"))


async def recreate_bare_database(sqlalchemy_dsn: str) -> None:
    """Drop and recreate the database with *no* extensions and no schema.

    This is the state a fresh production volume is in, which is exactly what the
    first migration has to be able to cope with.
    """
    import asyncpg

    plain = _to_plain_dsn(sqlalchemy_dsn)
    name = _database_name(plain)
    admin = await asyncpg.connect(_with_database(plain, "postgres"))
    try:
        # Names here are derived from a DSN we built ourselves, never test input.
        await admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{name}"')
    finally:
        await admin.close()


async def drop_database(sqlalchemy_dsn: str) -> None:
    """Drop the database if it exists. Only ever called on scratch databases."""
    import asyncpg

    plain = _to_plain_dsn(sqlalchemy_dsn)
    name = _database_name(plain)
    admin = await asyncpg.connect(_with_database(plain, "postgres"))
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    finally:
        await admin.close()

