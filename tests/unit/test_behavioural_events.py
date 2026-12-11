from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from backend.services.event_contract import BehaviouralEvent, event_identity
from backend.services.nhpp_simulator import daily_intensity, simulate_customer

START = datetime(2026, 12, 1, tzinfo=UTC)


def test_canonical_event_identity_and_json_round_trip():
    identity = event_identity("tenant-1", "cust:01", "login", START, 0)
    assert identity == UUID("dc34b30a-42c4-58ca-88d2-215544048c7b")
    event = BehaviouralEvent(
        schema_version="1", event_id=identity, tenant_id="tenant-1",
        customer_id="cust:01", event_type="login", timestamp="2026-12-01T05:30:00+05:30",
        sequence_id=0, source="aura.nhpp", payload={"feature": "login_frequency_30d"},
    )
    assert identity.version == 5
    assert event.timestamp == START and event.timestamp.tzinfo is UTC
    assert event.partition_key() == b"tenant-1:cust:01"
    assert BehaviouralEvent.model_validate_json(event.model_dump_json()) == event
    assert event.model_dump(mode="json")["timestamp"] == "2026-12-01T00:00:00Z"
    for tenant, customer, kind, timestamp, sequence in (
        ("tenant-2", "cust:01", "login", START, 0),
        ("tenant-1", "cust:02", "login", START, 0),
        ("tenant-1", "cust:01", "api_error", START, 0),
        ("tenant-1", "cust:01", "login", START + timedelta(microseconds=1), 0),
        ("tenant-1", "cust:01", "login", START, 1),
    ):
        assert event_identity(tenant, customer, kind, timestamp, sequence) != identity


@pytest.mark.parametrize("change", [
    {"timestamp": "2026-12-01T00:00:00"},
    {"timestamp": 1796083200},
    {"event_id": UUID(int=0)},
    {"payload": {"feature": "api_error_rate"}},
    {"payload": {"feature": "login_frequency_30d", "unexpected": 1}},
    {"schema_version": "2"},
    {"sequence_id": -1},
    {"event_type": "unknown"},
])
def test_event_contract_rejects_invalid_envelopes(change):
    data = dict(schema_version="1", event_id=event_identity("t", "c", "login", START, 0),
                tenant_id="t", customer_id="c", event_type="login", timestamp=START,
                sequence_id=0, source="aura.nhpp", payload={"feature": "login_frequency_30d"})
    with pytest.raises(ValidationError):
        BehaviouralEvent.model_validate(data | change)


def test_nhpp_is_seeded_ordered_and_confined_to_observation_window():
    duration = timedelta(days=30)
    args = ("tenant-1", "cust-01", {"login_frequency_30d": 30}, START, duration)
    events = list(simulate_customer(*args, seed=42))
    assert events == list(simulate_customer(*args, seed=42))
    assert events != list(simulate_customer(*args, seed=43))
    assert len({event.event_id for event in events}) == len(events) > 0
    timestamps = [event.timestamp for event in events]
    assert timestamps == sorted(timestamps)
    assert all(START <= timestamp < START + duration and timestamp.tzinfo is UTC for timestamp in timestamps)
    with pytest.raises(ValueError):
        simulate_customer("tenant-1", "cust-01", {}, START.replace(tzinfo=None), duration, seed=42)


def test_login_arrivals_follow_the_daily_intensity_profile():
    assert daily_intensity(1.0, 13, 13) == pytest.approx(1.65)
    assert daily_intensity(1.0, 13, 1) == pytest.approx(0.35)
    peak = trough = 0
    for index in range(40):
        for event in simulate_customer("t", str(index), {"login_frequency_30d": 30}, START, timedelta(days=30), 42):
            if event.event_type == "login":
                peak += 10 <= event.timestamp.hour < 16
                trough += event.timestamp.hour >= 22 or event.timestamp.hour < 4
    assert peak > 2 * trough > 0
