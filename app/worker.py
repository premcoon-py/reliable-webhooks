from __future__ import annotations

from datetime import datetime, timezone

import httpx
from celery import Celery
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.config import settings
from app.db import SessionLocal
from app.domain import next_attempt_time, sign_payload
from app.models import Delivery, DeliveryStatus

celery_app = Celery(
    "reliable_webhooks",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.beat_schedule = {
    "dispatch-due-webhooks": {
        "task": "app.worker.dispatch_due_deliveries",
        "schedule": 5.0,
    }
}
celery_app.conf.timezone = "UTC"


@celery_app.task(name="app.worker.dispatch_due_deliveries")
def dispatch_due_deliveries() -> int:
    """Claim due deliveries in small batches without workers blocking each other."""
    now = datetime.now(timezone.utc)
    with SessionLocal.begin() as session:
        due = session.scalars(
            select(Delivery)
            .where(
                Delivery.status == DeliveryStatus.pending,
                Delivery.next_attempt_at <= now,
            )
            .order_by(Delivery.next_attempt_at)
            .with_for_update(skip_locked=True)
            .limit(settings.delivery_batch_size)
        ).all()

        ids = []
        for delivery in due:
            delivery.status = DeliveryStatus.delivering
            ids.append(delivery.id)

    for delivery_id in ids:
        deliver_webhook.delay(delivery_id)
    return len(ids)


@celery_app.task(name="app.worker.deliver_webhook")
def deliver_webhook(delivery_id: str) -> None:
    with SessionLocal() as session:
        delivery = session.scalar(
            select(Delivery)
            .options(joinedload(Delivery.event), joinedload(Delivery.subscription))
            .where(Delivery.id == delivery_id)
        )
        if delivery is None or delivery.status != DeliveryStatus.delivering:
            return

        event = delivery.event
        subscription = delivery.subscription
        signature = sign_payload(subscription.secret, event.payload)
        headers = {
            "X-Webhook-Event-Id": event.id,
            "X-Webhook-Event-Type": event.event_type,
            "X-Webhook-Signature": signature,
            "Content-Type": "application/json",
        }

        delivery.attempt_count += 1
        try:
            response = httpx.post(
                subscription.url,
                json=event.payload,
                headers=headers,
                timeout=settings.delivery_timeout_seconds,
            )
            delivery.response_code = response.status_code
            response.raise_for_status()
        except httpx.HTTPError as exc:
            delivery.last_error = str(exc)[:2000]
            if delivery.attempt_count >= settings.max_delivery_attempts:
                delivery.status = DeliveryStatus.failed
            else:
                delivery.status = DeliveryStatus.pending
                delivery.next_attempt_at = next_attempt_time(delivery.attempt_count)
        else:
            delivery.status = DeliveryStatus.succeeded
            delivery.last_error = None

        session.commit()
