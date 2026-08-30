from typing import Any

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field

from app.models import DeliveryStatus


class SubscriptionCreate(BaseModel):
    url: AnyHttpUrl
    secret: str = Field(min_length=16, max_length=512)


class SubscriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    url: str
    is_active: bool


class EventCreate(BaseModel):
    type: str = Field(min_length=1, max_length=128)
    payload: dict[str, Any]


class EventRead(BaseModel):
    id: str
    type: str
    duplicate: bool
    delivery_count: int


class DeliveryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_id: str
    subscription_id: str
    status: DeliveryStatus
    attempt_count: int
    response_code: int | None
    last_error: str | None
