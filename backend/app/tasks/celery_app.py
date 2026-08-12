"""Celery application for production task execution.

In local/dev mode the pipeline runs as an asyncio background task directly
from the API layer (see app.services.pipeline). Celery is used in production
via docker-compose for durable, retried execution.
"""

import logging

from celery import Celery

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

celery = Celery(
    "synergyscout",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.sourcing"],
)

celery.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    worker_prefetch_multiplier=1,
)
