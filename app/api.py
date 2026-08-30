from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Delivery, Subscription
from app.schemas import DeliveryRead, EventCreate, EventRead, SubscriptionCreate, SubscriptionRead
from app.services import EventService

router = APIRouter(prefix="/v1")
SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/subscriptions", response_model=SubscriptionRead, status_code=status.HTTP_201_CREATED)
def create_subscription(data: SubscriptionCreate, session: SessionDep) -> Subscription:
    subscription = Subscription(url=str(data.url), secret=data.secret)
    session.add(subscription)
    session.commit()
    session.refresh(subscription)
    return subscription


@router.post("/events", response_model=EventRead, status_code=status.HTTP_202_ACCEPTED)
def create_event(
    data: EventCreate,
    session: SessionDep,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> EventRead:
    if not idempotency_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Idempotency-Key header is required",
        )

    event, duplicate, delivery_count = EventService(session).create_event(
        event_type=data.type,
        payload=data.payload,
        idempotency_key=idempotency_key,
    )
    return EventRead(
        id=event.id,
        type=event.event_type,
        duplicate=duplicate,
        delivery_count=delivery_count,
    )


@router.get("/deliveries/{delivery_id}", response_model=DeliveryRead)
def get_delivery(delivery_id: str, session: SessionDep) -> Delivery:
    delivery = session.scalar(select(Delivery).where(Delivery.id == delivery_id))
    if delivery is None:
        raise HTTPException(status_code=404, detail="Delivery not found")
    return delivery
