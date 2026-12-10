"""Opt-in real-broker test. Uses fresh groups and the current tail of each topic."""
import csv
import json
import os
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from itertools import islice
from pathlib import Path
from time import monotonic
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from backend.database.models import Base, Customer, CustomerEvent, EventOutbox, Tenant
from backend.database.session import build_engine
from backend.services.event_contract import BehaviouralEvent
from backend.services.nhpp_simulator import simulate_customer

RAW = "aura.events.raw"
VALIDATED = "aura.events.validated"
DLQ = "aura.events.dlq"


def test_real_kafka_ingestion_round_trip(tmp_path):
    bootstrap = os.getenv("AURA_TEST_KAFKA")
    if not bootstrap:
        pytest.skip("Set AURA_TEST_KAFKA to enable the real broker check")
    kafka = pytest.importorskip("confluent_kafka")
    from backend.services.kafka_processing import AcknowledgedPublisher, relay_pending, run_consumer
    from backend.services.kafka_producer import publish_events

    def reader(group):
        return kafka.Consumer({
            "bootstrap.servers": bootstrap, "group.id": group,
            "enable.auto.commit": False, "enable.auto.offset.store": False,
        })

    def tail(consumer, topic):
        metadata = consumer.list_topics(topic, timeout=5).topics[topic]
        assert metadata.error is None
        positions = []
        for partition in metadata.partitions:
            location = kafka.TopicPartition(topic, partition)
            _, location.offset = consumer.get_watermark_offsets(location, timeout=5)
            positions.append(location)
        return positions

    def records(consumer, count, matches):
        result = []
        deadline = monotonic() + 25
        while len(result) < count and monotonic() < deadline:
            msg = consumer.poll(0.5)
            if msg is not None:
                assert not msg.error(), msg.error()
                if matches(msg):
                    result.append(msg)
        assert len(result) == count
        return result

    engine = build_engine(f"sqlite:///{tmp_path / 'integration.sqlite'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    tenant = str(uuid4())
    group = f"aura-task3-{tenant}"
    start = datetime(2026, 11, 1, tzinfo=UTC)
    dataset = Path(__file__).resolve().parents[2] / "data/raw/AURA_Synthetic_Customer_Retention_Dataset.csv"
    workload = []
    with sessions.begin() as db, dataset.open(newline="", encoding="utf-8") as data:
        db.add(Tenant(id=tenant, name="Disposable Kafka integration"))
        db.flush()
        for index, row in enumerate(islice(csv.DictReader(data), 5)):
            customer = row.pop("customer_id")
            row.pop("churn")
            features = {key: int(value) if value.isdigit() else value for key, value in row.items()}
            db.add(Customer(id=f"fixture-{index}", tenant_id=tenant, customer_id=customer, features=features))
            workload.extend(simulate_customer(tenant, customer, features, start, timedelta(days=35), seed=42))
    assert workload

    raw_cursor = reader(group)
    validated_reader = reader(f"{group}-validated")
    dlq_reader = reader(f"{group}-dlq")
    try:
        offsets = raw_cursor.commit(offsets=tail(raw_cursor, RAW), asynchronous=False)
        assert all(offset.error is None for offset in offsets)
        validated_reader.assign(tail(validated_reader, VALIDATED))
        dlq_reader.assign(tail(dlq_reader, DLQ))
        with sessions() as db:
            before = {row.customer_id: row.features for row in db.scalars(select(Customer))}
        publication = publish_events(workload, bootstrap)
        assert (publication.generated, publication.delivered, publication.failed) == (len(workload), len(workload), 0)
        consumed = run_consumer(bootstrap, group, RAW, DLQ, sessions, start, limit=len(workload), idle_timeout=25)
        assert (consumed.accepted, consumed.duplicate, consumed.rejected, consumed.failed) == (len(workload), 0, 0, 0)
        with sessions() as db:
            ledger = db.scalar(select(func.count()).select_from(CustomerEvent))
            pending = db.scalar(select(func.count()).select_from(EventOutbox).where(EventOutbox.published_at.is_(None)))
            after = {row.customer_id: row.features for row in db.scalars(select(Customer))}
        assert ledger == pending == len(workload)
        assert before != after
        changed = sum(before[key] != value for key, value in after.items())
        for customer, features in after.items():
            customer_events = [event for event in workload if event.customer_id == customer]
            high = max(event.timestamp for event in customer_events)
            assert features["payment_failures_90d"] == before[customer]["payment_failures_90d"]
            assert features["unresolved_tickets"] == before[customer]["unresolved_tickets"]
            if high - start >= timedelta(days=30):
                assert features["login_frequency_30d"] == sum(
                    event.event_type == "login" and event.timestamp > high - timedelta(days=30)
                    for event in customer_events
                )

        publisher = AcknowledgedPublisher(bootstrap)
        relayed = relay_pending(sessions, publisher.publish, VALIDATED, limit=len(workload))
        assert (relayed.attempted, relayed.published, relayed.failed) == (len(workload), len(workload), 0)
        expected = {event.event_id: event for event in workload}
        keys = {event.partition_key() for event in workload}
        validated = records(validated_reader, len(workload), lambda msg: msg.key() in keys)
        for record in validated:
            envelope = BehaviouralEvent.model_validate_json(record.value())
            assert expected.pop(envelope.event_id) == envelope
            assert record.key() == envelope.partition_key()
        assert not expected

        duplicate = publish_events(workload[:3], bootstrap)
        assert duplicate.delivered == 3
        raw_tail = {position.partition: position.offset for position in tail(raw_cursor, RAW)}
        publisher.publish(RAW, f"{tenant}:invalid".encode(), {"schema_version": "unsupported"})
        restarted = run_consumer(bootstrap, group, RAW, DLQ, sessions, start, limit=4, idle_timeout=25)
        assert (restarted.accepted, restarted.duplicate, restarted.rejected, restarted.failed) == (0, 3, 1, 0)
        with sessions() as db:
            assert db.scalar(select(func.count()).select_from(CustomerEvent)) == ledger
            assert db.scalar(select(func.count()).select_from(EventOutbox)) == pending
            assert db.scalar(select(func.count()).select_from(EventOutbox).where(EventOutbox.published_at.is_(None))) == 0
            assert {row.customer_id: row.features for row in db.scalars(select(Customer))} == after
        rejected, = records(dlq_reader, 1, lambda msg: msg.key() in {
            f"{RAW}:{partition}:{offset}".encode() for partition, offset in raw_tail.items()
        })
        rejection = json.loads(rejected.value())
        assert rejection["reason"] == "invalid_schema"
        assert rejection["origin"]["topic"] == RAW
        print(json.dumps({
            "publication": asdict(publication), "ingestion": asdict(consumed),
            "ledger": ledger, "customers_with_feature_changes": changed, "outbox": pending,
            "relay": asdict(relayed), "validated_received": len(validated),
            "restarted_consumer": asdict(restarted), "dlq_received": 1,
        }))
    finally:
        raw_cursor.close()
        validated_reader.close()
        dlq_reader.close()
        engine.dispose()
