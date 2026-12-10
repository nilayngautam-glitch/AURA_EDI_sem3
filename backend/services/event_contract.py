"""Versioned wire contract for behavioural events."""
import json
from datetime import UTC, datetime
from typing import Annotated, Literal, Self
from uuid import UUID, uuid5

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

EVENT_NAMESPACE = UUID("c1146638-94a5-41f4-892e-3e3154deab05")
EventType = Literal["login", "payment_failure", "support_ticket_created", "support_ticket_resolved", "api_error"]
FEATURE_BY_EVENT = {
    "login": "login_frequency_30d",
    "payment_failure": "payment_failures_90d",
    "support_ticket_created": "support_tickets_30d",
    "support_ticket_resolved": "unresolved_tickets",
    "api_error": "api_error_rate",
}


def as_utc(timestamp: datetime) -> datetime:
    if timestamp.utcoffset() is None:
        raise ValueError("Event timestamps require a timezone offset")
    return timestamp.astimezone(UTC)


def event_identity(tenant_id: str, customer_id: str, event_type: EventType, timestamp: datetime, sequence_id: int) -> UUID:
    utc_text = as_utc(timestamp).isoformat(timespec="microseconds").replace("+00:00", "Z")
    name = json.dumps([tenant_id, customer_id, event_type, utc_text, sequence_id],
                      ensure_ascii=False, separators=(",", ":"))
    return uuid5(EVENT_NAMESPACE, name)


class EventPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    feature: Literal["login_frequency_30d", "payment_failures_90d", "support_tickets_30d", "unresolved_tickets", "api_error_rate"]


class BehaviouralEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal["1"]
    event_id: UUID
    tenant_id: Annotated[str, Field(min_length=1, max_length=36, pattern=r"^[^:\s]+$")]
    customer_id: Annotated[str, Field(min_length=1, max_length=160)]
    event_type: EventType
    timestamp: AwareDatetime
    sequence_id: Annotated[int, Field(strict=True, ge=0)]
    source: Literal["aura.nhpp"]
    payload: EventPayload

    @field_validator("timestamp", mode="before")
    @classmethod
    def timestamp_requires_datetime(cls, value: object) -> object:
        if not isinstance(value, (datetime, str)) or isinstance(value, str) and "T" not in value:
            raise ValueError("Supply an ISO 8601 timestamp or a timezone-aware datetime")
        return value

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return as_utc(value)

    @model_validator(mode="after")
    def validate_identity_and_payload(self) -> Self:
        if self.payload.feature != FEATURE_BY_EVENT[self.event_type]:
            raise ValueError("Payload feature does not match the event type")
        expected = event_identity(self.tenant_id, self.customer_id, self.event_type, self.timestamp, self.sequence_id)
        if self.event_id != expected:
            raise ValueError("event_id does not match the canonical UUIDv5")
        return self

    def partition_key(self) -> bytes:
        return f"{self.tenant_id}:{self.customer_id}".encode("utf-8")
