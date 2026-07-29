from datetime import UTC, datetime, timedelta

from celery import Celery
from sqlalchemy import select

from app.database import create_task_session_factory
from app.models import OutboxEvent


def enqueue_ingestion(document_id: str) -> OutboxEvent:
    return OutboxEvent(
        event_type="document.ingestion_requested",
        payload={"document_id": document_id},
    )


async def dispatch_outbox_once(celery: Celery, batch_size: int = 50) -> int:
    """Publish committed outbox events and mark successful deliveries."""
    now = datetime.now(UTC)
    task_engine, session_factory = create_task_session_factory()
    try:
        async with session_factory() as session:
            events = list(
                (
                    await session.scalars(
                        select(OutboxEvent)
                        .where(
                            OutboxEvent.delivered_at.is_(None),
                            OutboxEvent.available_at <= now,
                        )
                        .order_by(OutboxEvent.created_at)
                        .limit(batch_size)
                        .with_for_update(skip_locked=True)
                    )
                ).all()
            )
            delivered = 0
            for event in events:
                try:
                    if event.event_type == "document.ingestion_requested":
                        celery.send_task(
                            "atlasrag.ingest_document",
                            args=[str(event.payload["document_id"])],
                            task_id=str(event.id),
                        )
                    else:
                        raise ValueError(f"Unsupported outbox event: {event.event_type}")
                    event.delivered_at = now
                    event.last_error = None
                    delivered += 1
                except Exception as exc:
                    event.attempts += 1
                    event.last_error = type(exc).__name__
                    event.available_at = now + timedelta(
                        seconds=min(300, 2**event.attempts)
                    )
            await session.commit()
            return delivered
    finally:
        await task_engine.dispose()
