"""Migrations must succeed on a genuinely empty database.

`0001` creates a `pgvector` column, so it depends on `CREATE EXTENSION vector`
having run first. That statement used to be missing entirely, which meant the
schema only ever came into being through SQLAlchemy's `create_all` in tests and
through a hand-run `CREATE EXTENSION` in development — `alembic upgrade head`
against a clean volume failed. This test runs the real migration chain against a
scratch database with nothing in it and asserts the outcome, so the dependency
cannot silently regress.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import asyncpg
import pytest
from alembic.config import Config

from alembic import command
from tests.db import (
    drop_database,
    recreate_bare_database,
    sibling_dsn,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _plain(dsn: str) -> str:
    return dsn.replace("postgresql+asyncpg://", "postgresql://", 1)


def _run_migrations(dsn: str) -> None:
    """Run `alembic upgrade head` in-process against an explicit DSN.

    env.py reads the URL from `config.attributes` first, so the scratch database
    is targeted here rather than the one in application settings.
    """
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    cfg.attributes["sqlalchemy.url"] = dsn
    command.upgrade(cfg, "head")


@pytest.fixture
def bare_dsn(test_dsn):
    """A scratch database with no extensions and no tables, dropped afterwards."""
    dsn = sibling_dsn(test_dsn, "migrate")
    asyncio.run(recreate_bare_database(dsn))
    try:
        yield dsn
    finally:
        asyncio.run(drop_database(dsn))


def test_migrations_run_on_a_database_with_no_extensions(bare_dsn):
    """The whole chain applies cleanly to an empty volume."""
    _run_migrations(bare_dsn)

    async def check() -> None:
        conn = await asyncpg.connect(_plain(bare_dsn))
        try:
            extensions = {
                row["extname"] for row in await conn.fetch("SELECT extname FROM pg_extension")
            }
            assert "vector" in extensions, "0001 must create the pgvector extension"
            assert "pg_trgm" in extensions, "0001 must create pg_trgm for fuzzy name search"

            udt = await conn.fetchval(
                """
                SELECT udt_name FROM information_schema.columns
                WHERE table_name = 'candidate_profiles' AND column_name = 'embedding'
                """
            )
            assert udt == "vector", "embedding must be a real vector column, not a JSON/array"

            revision = await conn.fetchval("SELECT version_num FROM alembic_version")
            assert revision, "alembic_version must be stamped after upgrade"
        finally:
            await conn.close()

    asyncio.run(check())


def test_migrations_are_rerunnable_when_extensions_already_exist(bare_dsn):
    """`IF NOT EXISTS` means a pre-provisioned volume is fine too.

    Managed Postgres (RDS, Supabase, Neon) often has `vector` installed already.
    """

    async def preinstall() -> None:
        conn = await asyncpg.connect(_plain(bare_dsn))
        try:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            await conn.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        finally:
            await conn.close()

    asyncio.run(preinstall())
    _run_migrations(bare_dsn)  # must not raise "extension already exists"
