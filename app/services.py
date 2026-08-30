from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Delivery, Event, Subscription


class EventService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_event(
        self,
        *,
        event_type: str,
        payload: dict,
        idempotency_key: str,
    ) -> tuple[Event, bool, int]:
        existing = self.session.scalar(
            select(Event).where(Event.idempotency_key == idempotency_key)
        )
        if existing:
            count = len(existing.deliveries)
            return existing, True, count

        event = Event(
            event_type=event_type,
            payload=payload,
            idempotency_key=idempotency_key,
        )
        self.session.add(event)

        subscriptions = self.session.scalars(
            select(Subscription).where(Subscription.is_active.is_(True))
        ).all()
        for subscription in subscriptions:
            event.deliveries.append(Delivery(subscription_id=subscription.id))

        try:
            self.session.commit()
        except IntegrityError:
            # A concurrent request may have inserted the same idempotency key.
            self.session.rollback()
            winner = self.session.scalar(
                select(Event).where(Event.idempotency_key == idempotency_key)
            )
            if winner is None:
                raise
            return winner, True, len(winner.deliveries)

        self.session.refresh(event)
        return event, False, len(event.deliveries)
