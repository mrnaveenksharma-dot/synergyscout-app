from fastapi import APIRouter, Depends

from app.api.v1.endpoints import (
    auth,
    candidates,
    dashboard,
    jobs,
    providers,
    runs,
    search,
    settings,
    sourcing,
    talent_pool,
)
from app.core.auth import require_auth

api_router = APIRouter()

# Unauthenticated by necessity: these are how you *become* authenticated. Each
# route inside applies its own rate limit.
api_router.include_router(auth.router)

# Everything else is gated here rather than per-endpoint, so a new endpoint file
# is protected the moment it is mounted — no decorator to forget.
protected = APIRouter(dependencies=[Depends(require_auth)])
protected.include_router(jobs.router)
protected.include_router(candidates.router)
protected.include_router(sourcing.router)
protected.include_router(search.router)
protected.include_router(providers.router)
protected.include_router(settings.router)
protected.include_router(talent_pool.router)
protected.include_router(dashboard.router)
protected.include_router(runs.router)

api_router.include_router(protected)
