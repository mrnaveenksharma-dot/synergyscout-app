import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.core.config import get_settings
from app.models import Base

config = context.config

# Precedence: a URL handed in programmatically (config.attributes, used by the
# migration tests), then ALEMBIC_DATABASE_URL, then application settings. Without
# this, every caller was silently redirected to settings.database_url — so a
# migration aimed at a scratch database ran against the development one instead.
_override = config.attributes.get("sqlalchemy.url") or os.environ.get("ALEMBIC_DATABASE_URL")
config.set_main_option("sqlalchemy.url", _override or get_settings().database_url)

if config.config_file_name is not None:
    # `disable_existing_loggers` defaults to True, which switches off every
    # logger that already exists rather than just reconfiguring the ones named
    # in alembic.ini. Harmless when `alembic upgrade` is its own process, but the
    # migration tests run it in-process: one `upgrade` and the application's own
    # loggers — `app.services.pipeline` among them — went permanently silent for
    # the rest of the session. A run's own log is how the pre-screen and the
    # per-run budget report what they did, so losing it is not cosmetic.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
