"""Shared pytest fixtures.

Two concerns:

1. Provider quota isolation. The :class:`~app.services.providers.QuotaStore`
   persists to ``~/.synergyscout/provider_quota.json``, so a real pipeline run
   can exhaust a provider's quota and make tests that expect a provider to be
   "available" fail. Counters are reset around every test.

2. A real PostgreSQL session. The schema uses a ``pgvector`` column and the
   defects worth regression-testing (candidate dedupe, filter-before-limit,
   vector search) are database-level, so SQLite is not a substitute. Tests that
   need a database request the ``db_session`` fixture; it skips cleanly when no
   PostgreSQL with the ``vector`` extension is reachable.
"""

from __future__ import annotations

import asyncio

import pytest
import pytest_asyncio

from app.services import providers
from tests.db import create_test_database, resolve_test_dsn


@pytest.fixture(autouse=True)
def _reset_provider_quota():
    providers._store.counters.clear()
    yield
    providers._store.counters.clear()


@pytest.fixture(scope="session")
def test_dsn() -> str:
    dsn = resolve_test_dsn()
    if dsn is None:
        pytest.skip(
            "no reachable PostgreSQL with the 'vector' extension; "
            "set TEST_DATABASE_URL to run database-backed tests"
        )
    return dsn


@pytest.fixture(scope="session")
def _schema(test_dsn: str) -> str:
    """Create the test database and the full schema once per session."""
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.models import Base

    async def setup() -> None:
        await create_test_database(test_dsn)
        engine = create_async_engine(test_dsn)
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
                await conn.run_sync(Base.metadata.create_all)
        finally:
            await engine.dispose()

    asyncio.run(setup())
    return test_dsn


@pytest_asyncio.fixture
async def db_engine(_schema: str):
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(_schema)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine):
    """A session whose writes are rolled back after the test.

    The session joins an outer transaction that is never committed, so a
    ``session.commit()`` inside application code lands on a savepoint. Every
    test therefore starts from an empty schema without re-creating it.
    """
    from sqlalchemy.ext.asyncio import AsyncSession

    async with db_engine.connect() as conn:
        outer = await conn.begin()
        session = AsyncSession(
            bind=conn,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            await session.close()
            await outer.rollback()
