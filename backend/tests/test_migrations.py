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
import logging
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


def _run_migrations(dsn: str, revision: str = "head") -> None:
    """Run `alembic upgrade` in-process against an explicit DSN.

    env.py reads the URL from `config.attributes` first, so the scratch database
    is targeted here rather than the one in application settings.
    """
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    cfg.attributes["sqlalchemy.url"] = dsn
    command.upgrade(cfg, revision)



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

            # 0011 must add the HNSW index the semantic search relies on — without
            # it every search is a sequential scan. It is a partial index over the
            # semantic rows only, matching the query's WHERE clause.
            index = await conn.fetchval(
                """
                SELECT indexdef FROM pg_indexes
                WHERE tablename = 'candidate_profiles'
                  AND indexname = 'ix_candidate_profiles_embedding_hnsw'
                """
            )
            assert index, "0011 must create the HNSW index on candidate_profiles.embedding"
            assert "hnsw" in index.lower(), "the index must be HNSW, not a plain btree"
            assert "embedding_is_semantic" in index, "the index must be partial (semantic rows)"

            # 0012 must create the run-bookkeeping tables: the seen-URL ledger
            # (so a re-run skips URLs already fetched) and the per-run record.
            tables = {
                row["table_name"]
                for row in await conn.fetch(
                    """
                    SELECT table_name FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_name IN ('sourcing_seen_urls', 'sourcing_runs', 'outreach_events', 'outreach_enrollments')
                    """
                )
            }
            assert "sourcing_seen_urls" in tables, "0012 must create the seen-URL ledger"
            assert "sourcing_runs" in tables, "0012 must create the run record table"
            assert "outreach_events" in tables, "0013 must create the outreach timeline table"
            assert "outreach_enrollments" in tables, "0014 must create the follow-up cadence table"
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


def test_0007_canonicalises_urls_and_backfills_one_key_per_person(bare_dsn):
    """The `dedupe_key` backfill must survive real, messy stored data.

    Migrated onto 0006 first, then rows are inserted in the shapes the search
    engines actually returned before canonicalisation existed — `www.`, a trailing
    slash, `?originalSubdomain=in`. Two of them are the same human. Then 0007 runs.

    This is the case that only exists on the user's already-populated database, so
    it cannot be caught by the model tests: the unique index at the end of 0007
    fails outright if the backfill hands the same key to both rows.
    """
    _run_migrations(bare_dsn, "0006")

    async def seed() -> None:
        conn = await asyncpg.connect(_plain(bare_dsn))
        try:
            await conn.execute(
                """
                INSERT INTO candidate_profiles
                    (id, full_name, linkedin_url, github_url, created_at)
                VALUES
                    ('older',  'Rahul Sharma', 'https://www.linkedin.com/in/Rahul-Sharma/?originalSubdomain=in', NULL, '2026-01-01'),
                    ('newer',  'Rahul Sharma', 'https://linkedin.com/in/rahul-sharma',  NULL, '2026-02-01'),
                    ('gh',     'Jane Doe',     NULL, 'https://www.github.com/JaneDoe/',  '2026-01-01'),
                    ('repo',   'Sam Repo',     NULL, 'https://github.com/sam/project',   '2026-01-01'),
                    ('nokey',  'Anonymous A',  NULL, NULL, '2026-01-01'),
                    ('nokey2', 'Anonymous A',  NULL, NULL, '2026-01-02')
                """
            )
        finally:
            await conn.close()

    asyncio.run(seed())
    _run_migrations(bare_dsn)

    async def check() -> None:
        conn = await asyncpg.connect(_plain(bare_dsn))
        try:
            rows = {
                r["id"]: r
                for r in await conn.fetch(
                    "SELECT id, linkedin_url, github_url, dedupe_key FROM candidate_profiles"
                )
            }

            # Canonical form, matching app.core.urls.canonical_url exactly.
            assert rows["older"]["linkedin_url"] == "https://linkedin.com/in/rahul-sharma"
            assert rows["newer"]["linkedin_url"] == "https://linkedin.com/in/rahul-sharma"
            assert rows["gh"]["github_url"] == "https://github.com/janedoe"

            # Same person twice: the older row keeps the key, the newer one is left
            # NULL for the user to merge rather than deleted.
            assert rows["older"]["dedupe_key"] == "li:rahul-sharma"
            assert rows["newer"]["dedupe_key"] is None

            assert rows["gh"]["dedupe_key"] == "gh:janedoe"
            # A repository URL is not an identity — `github.com/sam/project` must not
            # become `gh:sam`, or every contributor to a repo merges into one row.
            assert rows["repo"]["dedupe_key"] is None
            # Nothing unique, and a shared name is not unique. Both stay separate.
            assert rows["nokey"]["dedupe_key"] is None
            assert rows["nokey2"]["dedupe_key"] is None

            index = await conn.fetchval(
                """
                SELECT indexdef FROM pg_indexes
                WHERE tablename = 'candidate_profiles'
                  AND indexname = 'ix_candidate_profiles_dedupe_key'
                """
            )
            assert index and "UNIQUE" in index, "dedupe_key must be enforced, not advisory"

            # The old UNIQUE on linkedin_url has to be gone: both Rahul rows now hold
            # the same canonical string, which that constraint would have rejected.
            unique_url = await conn.fetchval(
                """
                SELECT count(*) FROM pg_constraint c
                JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY (c.conkey)
                WHERE c.conrelid = 'candidate_profiles'::regclass
                  AND c.contype = 'u' AND a.attname = 'linkedin_url'
                """
            )
            assert unique_url == 0
        finally:
            await conn.close()

    asyncio.run(check())


def test_running_migrations_does_not_silence_the_application_loggers(bare_dsn):
    """`fileConfig` disables every pre-existing logger unless told not to.

    Harmless when `alembic upgrade` is its own process, which is how it runs in
    production. In-process — which is how these tests run it, and how any future
    startup-time migration would — one upgrade set `disabled = True` on every
    logger not named in `alembic.ini`, `app.services.pipeline` among them, for
    the rest of the interpreter's life. Found because the pre-screen and
    per-run-budget log lines asserted on in `tests/test_run_budget.py` vanished
    depending on which order the files ran in. A run's log is the only account of
    what it chose to spend money on, so this pins the
    `disable_existing_loggers=False` in `alembic/env.py`.
    """
    logger = logging.getLogger("app.services.pipeline")
    assert logger.disabled is False, "precondition: the logger starts enabled"

    _run_migrations(bare_dsn)

    assert logger.disabled is False
    assert logging.getLogger("app.services.prescreen").disabled is False

