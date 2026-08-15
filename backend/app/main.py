"""Synergy Scout — FastAPI application entrypoint."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import engine
from app.core.logging import setup_logging
from app.core.runtime_settings import load_overlay_from_db

settings = get_settings()
setup_logging(settings.debug)

logger = logging.getLogger(__name__)


def _cors_origins() -> list[str]:
    """Explicit origins only.

    The session cookie means `allow_credentials=True`, and a wildcard origin
    combined with credentials would let any website in a signed-in browser call
    this API. Reject `"*"` outright rather than let it look like it works.
    """
    origins = [o for o in settings.cors_origins if o and o != "*"]
    if len(origins) != len(settings.cors_origins):
        logger.warning(
            "ignoring wildcard CORS origin: credentialed requests require explicit origins"
        )
    return origins


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        from app.core.database import SessionLocal

        async with SessionLocal() as session:
            await load_overlay_from_db(session)
    except Exception:
        logger.exception("failed to load runtime settings — continuing with .env defaults")

    # Any job still marked as running was orphaned by whatever stopped the last
    # process — most often the restart that led here. Left alone it shows as
    # in-progress forever on the dashboard and cannot be re-run.
    try:
        from app.core.database import SessionLocal
        from app.services.job_state import reap_stale_jobs

        async with SessionLocal() as session:
            await reap_stale_jobs(session)
    except Exception:
        logger.exception("could not reap abandoned sourcing runs")

    # Say out loud which of the three states the API is in. An unclaimed or
    # auth-disabled instance is fine on a laptop and dangerous on a host, and the
    # only way anyone notices is if it is in the log they already read.
    from app.core.auth import is_configured

    if settings.auth_disabled:
        logger.warning(
            "AUTH_DISABLED is set: local connections bypass sign-in. "
            "Remote connections are refused regardless."
        )
    elif not is_configured():
        logger.warning(
            "No password set. The API will reject every request until one is "
            "created from this machine (the app prompts on first load)."
        )
    else:
        logger.info("authentication active")

    yield
    # Close the pooled httpx clients (C1) before the loop goes away, then the DB
    # engine. Order matters: the clients live on this loop.
    from app.core.http import aclose_all

    await aclose_all()
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Automated recruitment sourcing engine — Synergy Scout.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name, "version": "0.1.0"}
