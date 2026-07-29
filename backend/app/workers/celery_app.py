import asyncio
import uuid

from celery import Celery

from app.config import get_settings
from app.ingestion import ingest_document
from app.outbox import dispatch_outbox_once

settings = get_settings()
celery_app = Celery("atlasrag", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_track_started=True,
    task_time_limit=600,
    task_soft_time_limit=540,
    beat_schedule={
        "dispatch-outbox": {
            "task": "atlasrag.dispatch_outbox",
            "schedule": 5.0,
        }
    },
)


@celery_app.task(  # type: ignore[untyped-decorator]
    name="atlasrag.ingest_document",
    autoretry_for=(ConnectionError, TimeoutError),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)
def ingest_document_task(document_id: str) -> None:
    asyncio.run(ingest_document(uuid.UUID(document_id)))


@celery_app.task(name="atlasrag.dispatch_outbox")  # type: ignore[untyped-decorator]
def dispatch_outbox_task() -> int:
    return asyncio.run(dispatch_outbox_once(celery_app))
