"""Validate and atomically apply one raw Kafka event to SQLite."""
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert

from backend.database.models import Customer, CustomerEvent, CustomerStreamState, EventOutbox, Tenant
from .event_contract import FEATURE_BY_EVENT, BehaviouralEvent, as_utc

STREAM_PROVENANCE = "kafka:aura.nhpp"
WINDOWS = {
    "login": ("login_frequency_30d", timedelta(days=30)),
    "support_ticket_created": ("support_tickets_30d", timedelta(days=30)),
    "payment_failure": ("payment_failures_90d", timedelta(days=90)),
}


class RejectedEvent(ValueError):
    """A permanent input rejection with a safe reason code."""


class Outcome(StrEnum):
    ACCEPTED = "accepted"
    DUPLICATE = "duplicate"
    REJECTED = "rejected"


def decode_event(value: bytes | None, key: bytes | None) -> BehaviouralEvent:
    if value is None:
        raise RejectedEvent("invalid_json")
    try:
        event = BehaviouralEvent.model_validate_json(value)
    except ValidationError as exc:
        error = exc.errors(include_url=False, include_input=False)
        if any(item["type"] == "json_invalid" for item in error):
            reason = "invalid_json"
        elif any(item["loc"] == ("event_type",) and item["type"] == "literal_error" for item in error):
            reason = "unsupported_event_type"
        elif any((item["loc"] == ("event_id",) and item["type"] != "missing")
                 or "canonical UUIDv5" in item["msg"] for item in error):
            reason = "invalid_event_identity"
        else:
            reason = "invalid_schema"
        raise RejectedEvent(reason) from None
    if key != event.partition_key():
        raise RejectedEvent("incorrect_partition_key")
    return event


def _database_utc(timestamp: datetime) -> datetime:
    return timestamp.replace(tzinfo=UTC) if timestamp.tzinfo is None else as_utc(timestamp)


def _update_features(db, customer_pk: str, event: BehaviouralEvent, observation_start: datetime) -> None:
    state = db.get(CustomerStreamState, customer_pk)
    if state is None:
        state = CustomerStreamState(customer_pk=customer_pk, observation_start=observation_start)
        db.add(state)
    elif _database_utc(state.observation_start) != observation_start:
        raise ValueError("Observation start differs from the persisted customer stream baseline")
    if event.timestamp < observation_start:
        return
    watermark = max(event.timestamp, _database_utc(state.watermark)) if state.watermark else event.timestamp
    state.watermark = watermark

    customer = db.get(Customer, customer_pk)
    features = dict(customer.features)
    stream = (
        CustomerEvent.tenant_id == event.tenant_id,
        CustomerEvent.customer_pk == customer_pk,
        CustomerEvent.provenance == STREAM_PROVENANCE,
        CustomerEvent.timestamp >= observation_start,
        CustomerEvent.timestamp <= watermark,
    )
    for event_type, (feature, duration) in WINDOWS.items():
        if feature in features and watermark - observation_start >= duration:
            features[feature] = db.scalar(select(func.count()).select_from(CustomerEvent).where(
                *stream, CustomerEvent.event_type == event_type, CustomerEvent.timestamp > watermark - duration,
            ))
    if "last_activity_days" in features and watermark - observation_start >= timedelta(days=30):
        last_login = db.scalar(select(func.max(CustomerEvent.timestamp)).where(*stream, CustomerEvent.event_type == "login"))
        if last_login is not None:
            features["last_activity_days"] = (watermark - _database_utc(last_login)).days
    if features != customer.features:
        customer.features = features


def persist_event(session_factory, event: BehaviouralEvent, observation_start: datetime) -> Outcome:
    observation_start = as_utc(observation_start)
    with session_factory.begin() as db:
        if db.get(Tenant, event.tenant_id) is None:
            raise RejectedEvent("unknown_tenant")
        customer_pk = db.scalar(select(Customer.id).where(
            Customer.tenant_id == event.tenant_id, Customer.customer_id == event.customer_id,
        ))
        if customer_pk is None:
            elsewhere = db.scalar(select(Customer.id).where(Customer.customer_id == event.customer_id).limit(1))
            raise RejectedEvent("cross_tenant_customer" if elsewhere else "unknown_customer")
        statement = insert(CustomerEvent).values(
            id=str(event.event_id), tenant_id=event.tenant_id, customer_pk=customer_pk,
            event_type=event.event_type, timestamp=event.timestamp, payload=event.payload.model_dump(mode="json"),
            provenance=STREAM_PROVENANCE,
        ).on_conflict_do_nothing(index_elements=[CustomerEvent.id]).returning(CustomerEvent.id)
        if db.scalar(statement) is None:
            return Outcome.DUPLICATE
        _update_features(db, customer_pk, event, observation_start)
        db.add(EventOutbox(
            event_id=str(event.event_id), partition_key=event.partition_key().decode("utf-8"),
            payload=event.model_dump(mode="json"),
        ))
    return Outcome.ACCEPTED
