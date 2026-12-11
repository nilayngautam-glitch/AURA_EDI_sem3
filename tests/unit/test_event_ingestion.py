from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.orm import sessionmaker

from backend.database.models import Base, Customer, CustomerEvent, CustomerStreamState, EventOutbox, Tenant
from backend.database.session import build_engine
from backend.services.event_contract import FEATURE_BY_EVENT, BehaviouralEvent, event_identity
from backend.services.event_ingestion import Outcome, RejectedEvent, decode_event, persist_event

BEGIN = datetime(2026, 9, 1, tzinfo=UTC)
FEATURES = {
    "login_frequency_30d": 18, "last_activity_days": 12, "support_tickets_30d": 5,
    "payment_failures_90d": 4, "unresolved_tickets": 0, "api_error_rate": 4.5,
}


def wire_event(kind="login", day=35, sequence=0, tenant="demo-a", customer="C001"):
    timestamp = BEGIN + timedelta(days=day)
    return BehaviouralEvent(
        schema_version="1", event_id=event_identity(tenant, customer, kind, timestamp, sequence),
        tenant_id=tenant, customer_id=customer, event_type=kind, timestamp=timestamp,
        sequence_id=sequence, source="aura.nhpp", payload={"feature": FEATURE_BY_EVENT[kind]},
    )


@pytest.fixture
def sessions(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'events.sqlite'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    with factory.begin() as db:
        db.add_all([Tenant(id="demo-a", name="A"), Tenant(id="demo-b", name="B")])
        db.flush()
        db.add_all([
            Customer(id="a1", tenant_id="demo-a", customer_id="C001", features=dict(FEATURES)),
            Customer(id="b1", tenant_id="demo-b", customer_id="C002", features=dict(FEATURES)),
        ])
        db.flush()
        db.add(CustomerEvent(id="manual-event", tenant_id="demo-a", customer_pk="a1", event_type="login",
                             timestamp=BEGIN + timedelta(days=30), payload={}, provenance="simulated"))
    yield factory
    engine.dispose()


@pytest.mark.parametrize("change,reason", [
    (lambda _: b"{bad", "invalid_json"),
    (lambda data: data.replace(b'"1"', b'"2"', 1), "invalid_schema"),
    (lambda data: data.replace(b'"login"', b'"logout"'), "unsupported_event_type"),
    (lambda data: data.replace(b'"sequence_id":0', b'"sequence_id":1'), "invalid_event_identity"),
])
def test_decode_rejects_invalid_input(change, reason):
    envelope = wire_event()
    with pytest.raises(RejectedEvent, match=reason):
        decode_event(change(envelope.model_dump_json().encode()), envelope.partition_key())


def test_decode_rejects_incorrect_key():
    with pytest.raises(RejectedEvent, match="incorrect_partition_key"):
        decode_event(wire_event().model_dump_json().encode(), b"demo-b:C001")


@pytest.mark.parametrize("tenant,customer,reason", [
    ("missing", "C001", "unknown_tenant"),
    ("demo-a", "missing", "unknown_customer"),
    ("demo-a", "C002", "cross_tenant_customer"),
])
def test_scoped_ownership(sessions, tenant, customer, reason):
    with pytest.raises(RejectedEvent, match=reason):
        persist_event(sessions, wire_event(tenant=tenant, customer=customer), BEGIN)
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(EventOutbox)) == 0


def test_aggregation_time_policy_replay_and_outbox(sessions):
    newest = wire_event("login", day=39)
    events = [
        wire_event("login", day=-1), wire_event("login", day=1), newest,
        wire_event("login", day=25), wire_event("support_ticket_created", day=26),
        wire_event("support_ticket_resolved", day=43), wire_event("api_error", day=44),
    ]
    for item in events:
        assert persist_event(sessions, item, BEGIN) == Outcome.ACCEPTED
    assert persist_event(sessions, newest, BEGIN) == Outcome.DUPLICATE
    with sessions() as db:
        features = db.get(Customer, "a1").features
        assert features == FEATURES | {"login_frequency_30d": 2, "last_activity_days": 5, "support_tickets_30d": 1}
        assert db.get(Customer, "b1").features == FEATURES
        assert db.scalar(select(func.count()).select_from(EventOutbox)) == len(events)
        assert db.scalar(select(func.count()).select_from(CustomerEvent)) == len(events) + 1
        assert db.get(CustomerEvent, "manual-event") is not None
        assert db.get(EventOutbox, str(newest.event_id)).payload == newest.model_dump(mode="json")
    assert persist_event(sessions, wire_event("payment_failure", day=91), BEGIN) == Outcome.ACCEPTED
    with sessions() as db:
        assert db.get(Customer, "a1").features["payment_failures_90d"] == 1


def test_imported_features_are_preserved_without_full_coverage(sessions):
    assert persist_event(sessions, wire_event(day=5), BEGIN) == Outcome.ACCEPTED
    with sessions() as db:
        assert db.get(Customer, "a1").features == FEATURES


def test_outbox_insert_failure_rolls_back_everything(sessions):
    def fail_outbox(*_):
        raise RuntimeError("injected outbox failure")
    event.listen(EventOutbox, "before_insert", fail_outbox)
    item = wire_event()
    try:
        with pytest.raises(RuntimeError, match="injected outbox"):
            persist_event(sessions, item, BEGIN)
    finally:
        event.remove(EventOutbox, "before_insert", fail_outbox)
    with sessions() as db:
        assert db.get(CustomerEvent, str(item.event_id)) is None
        assert db.get(EventOutbox, str(item.event_id)) is None
        assert db.get(CustomerStreamState, "a1") is None
        assert db.get(Customer, "a1").features == FEATURES
    assert persist_event(sessions, item, BEGIN) == Outcome.ACCEPTED


def test_offset_follows_durable_sql_or_dlq(sessions):
    pytest.importorskip("confluent_kafka")
    from backend.services.kafka_processing import process_message

    item = wire_event()
    message = SimpleNamespace(
        value=lambda: item.model_dump_json().encode(), key=item.partition_key,
        offset=lambda: 9, partition=lambda: 0, topic=lambda: "aura.events.raw",
    )
    history = []

    def commit(**kwargs):
        assert kwargs == {"message": message, "asynchronous": False}
        with sessions() as db:
            assert db.get(EventOutbox, str(item.event_id)) is not None
        history.append("commit")
        return []

    consumer = SimpleNamespace(commit=commit)

    def publish(topic, key, envelope):
        assert envelope["reason"] == "invalid_json"
        assert "raw_value" not in envelope
        assert envelope["origin"]["offset"] == 9
        history.append("dlq ack")

    assert process_message(message, consumer, publish, sessions, BEGIN, "dlq") == Outcome.ACCEPTED
    message.value = lambda: b"{"
    assert process_message(message, consumer, publish, sessions, BEGIN, "dlq") == Outcome.REJECTED
    assert history == ["commit", "dlq ack", "commit"]

    def unavailable(*_):
        raise TimeoutError("Kafka unavailable")

    with pytest.raises(TimeoutError):
        process_message(message, consumer, unavailable, sessions, BEGIN, "dlq")
    message.value = lambda: item.model_dump_json().encode()
    with pytest.raises(TimeoutError):
        process_message(message, consumer, publish, SimpleNamespace(begin=unavailable), BEGIN, "dlq")
    assert history == ["commit", "dlq ack", "commit"]


def test_outbox_retries_and_marks_after_ack(sessions):
    pytest.importorskip("confluent_kafka")
    from backend.services.kafka_processing import relay_pending

    item = wire_event()
    persist_event(sessions, item, BEGIN)

    def offline(*_):
        raise TimeoutError("Kafka unavailable")

    result = relay_pending(sessions, offline, "validated")
    assert (result.attempted, result.published, result.failed) == (1, 0, 1)
    with sessions() as db:
        row = db.get(EventOutbox, str(item.event_id))
        assert (row.attempts, row.published_at, row.last_error) == (1, None, "TimeoutError")

    def acknowledge(topic, key, payload):
        assert (topic, key, payload) == ("validated", item.partition_key(), item.model_dump(mode="json"))
        with sessions() as db:
            assert db.get(EventOutbox, str(item.event_id)).published_at is None

    result = relay_pending(sessions, acknowledge, "validated")
    assert (result.attempted, result.published, result.failed) == (1, 1, 0)
    with sessions() as db:
        row = db.get(EventOutbox, str(item.event_id))
        assert row.attempts == 2 and row.published_at is not None and row.last_error is None


def test_acknowledged_outbox_can_republish_after_database_status_failure(sessions):
    pytest.importorskip("confluent_kafka")
    from backend.services.kafka_processing import relay_pending

    item = wire_event()
    persist_event(sessions, item, BEGIN)
    deliveries = []

    def publish(topic, key, payload):
        deliveries.append((key, payload["event_id"]))

    def fail_status(_mapper, _connection, row):
        if row.published_at is not None:
            raise RuntimeError("injected status failure")

    event.listen(EventOutbox, "before_update", fail_status)
    try:
        result = relay_pending(sessions, publish, "validated")
        assert (result.acknowledged, result.published, result.failed) == (1, 0, 1)
    finally:
        event.remove(EventOutbox, "before_update", fail_status)
    result = relay_pending(sessions, publish, "validated")
    assert (result.acknowledged, result.published, result.failed) == (1, 1, 0)
    assert deliveries == [(item.partition_key(), str(item.event_id))] * 2
