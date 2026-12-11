"""Generate seeded NHPP streams without changing manual analysis timelines."""
import heapq
import json
import math
import random
from collections.abc import Iterator, Mapping
from datetime import datetime, timedelta

from .event_contract import FEATURE_BY_EVENT, BehaviouralEvent, EventType, as_utc, event_identity

# Baseline arrivals/day, model-feature scaling denominator, and peak UTC hour.
PROFILES: dict[EventType, tuple[float, float, float]] = {
    "login": (0.45, 30, 13),
    "payment_failure": (0.06, 8, 3),
    "support_ticket_created": (0.10, 12, 14),
    "support_ticket_resolved": (0.06, 10, 16),
    "api_error": (0.16, 10, 12),
}
AMPLITUDE = 0.65


def daily_intensity(mean_per_day: float, peak_hour: float, utc_hour: float) -> float:
    return mean_per_day * (1 + AMPLITUDE * math.cos(math.tau * (utc_hour - peak_hour) / 24))


def _stream(tenant_id: str, customer_id: str, features: Mapping[str, object],
            event_type: EventType, start: datetime, end: datetime, seed: int) -> Iterator[BehaviouralEvent]:
    baseline, scale, peak = PROFILES[event_type]
    feature = FEATURE_BY_EVENT[event_type]
    try:
        value = float(features.get(feature, 0))
    except (TypeError, ValueError):
        value = 0.0
    mean = baseline * (1 + min(1.0, max(0.0, value) / scale)) if math.isfinite(value) else baseline
    bound = mean * (1 + AMPLITUDE)
    rng = random.Random(json.dumps([seed, tenant_id, customer_id, event_type], ensure_ascii=False))
    start_hour = (start - start.replace(hour=0, minute=0, second=0, microsecond=0)).total_seconds() / 3600
    elapsed_days = 0.0
    limit = (end - start).total_seconds() / 86400
    sequence = 0
    while True:
        elapsed_days += rng.expovariate(bound)
        if elapsed_days >= limit:
            return
        utc_hour = (start_hour + elapsed_days * 24) % 24
        if rng.random() * bound >= daily_intensity(mean, peak, utc_hour):
            continue
        timestamp = start + timedelta(days=elapsed_days)
        if timestamp >= end:
            return
        yield BehaviouralEvent(
            schema_version="1", tenant_id=tenant_id, customer_id=customer_id,
            event_type=event_type, timestamp=timestamp, sequence_id=sequence, source="aura.nhpp",
            event_id=event_identity(tenant_id, customer_id, event_type, timestamp, sequence),
            payload={"feature": feature},
        )
        sequence += 1


def simulate_customer(tenant_id: str, customer_id: str, features: Mapping[str, object],
                      start: datetime, duration: timedelta, seed: int) -> Iterator[BehaviouralEvent]:
    start = as_utc(start)
    if duration <= timedelta(0):
        raise ValueError("Observation duration must be positive")
    end = start + duration
    streams = [_stream(tenant_id, customer_id, features, event_type, start, end, seed) for event_type in PROFILES]
    return heapq.merge(*streams, key=lambda event: event.timestamp)
