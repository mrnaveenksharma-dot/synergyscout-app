"""Provider status: report free-tier quotas and usage for the federated data sources."""

import logging

from fastapi import APIRouter

from app.services.providers import quota_summary
from app.services.usage import usage_summary

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("/status")
async def provider_status() -> dict:
    """Return remaining free-tier allowances and per-platform usage."""
    return {"providers": quota_summary(), "usage": usage_summary()}
