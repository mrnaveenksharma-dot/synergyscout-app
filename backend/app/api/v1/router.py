from fastapi import APIRouter

from app.api.v1.endpoints import (
    candidates,
    dashboard,
    jobs,
    providers,
    search,
    settings,
    sourcing,
    talent_pool,
)

api_router = APIRouter()
api_router.include_router(jobs.router)
api_router.include_router(candidates.router)
api_router.include_router(sourcing.router)
api_router.include_router(search.router)
api_router.include_router(providers.router)
api_router.include_router(settings.router)
api_router.include_router(talent_pool.router)
api_router.include_router(dashboard.router)
