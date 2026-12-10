"""Generate or publish a tenant-scoped synthetic NHPP workload."""
import argparse
import json
import math
import os
from dataclasses import asdict
from datetime import datetime, timedelta
from time import monotonic
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from backend.database.models import Customer
from backend.database.session import SessionLocal
from backend.services.event_contract import BehaviouralEvent, as_utc
from backend.services.nhpp_simulator import simulate_customer


def tenant_events(args, start, duration):
    query = select(Customer.customer_id, Customer.features).where(Customer.tenant_id == args.tenant)
    if args.customer is not None:
        query = query.where(Customer.customer_id == args.customer)
    query = query.order_by(Customer.customer_id).limit(args.count or 5).execution_options(yield_per=128)
    with SessionLocal() as db:
        rows = iter(db.execute(query))
        first = next(rows, None)
        if first is None:
            raise ValueError("No customers match this tenant and customer selection")
        yield from simulate_customer(args.tenant, *first, start, duration, args.seed)
        for customer_id, features in rows:
            yield from simulate_customer(args.tenant, customer_id, features, start, duration, args.seed)


def verify_publication(bootstrap, topic, receipts):
    from confluent_kafka import Consumer, TopicPartition

    starts = {}
    for partition, offset in receipts:
        starts.setdefault(partition, offset)
        starts[partition] = min(starts[partition], offset)
    consumer = Consumer({
        "bootstrap.servers": bootstrap, "group.id": f"aura-task2-verify-{uuid4()}",
        "enable.auto.commit": False, "enable.auto.offset.store": False,
    })
    received = 0
    try:
        consumer.assign([TopicPartition(topic, partition, offset) for partition, offset in starts.items()])
        deadline = monotonic() + 20
        while receipts and monotonic() < deadline:
            message = consumer.poll(1)
            if message is None:
                continue
            if message.error():
                raise RuntimeError(f"Kafka verification failed: {message.error()}")
            position = (message.partition(), message.offset())
            expected = receipts.get(position)
            if expected is None:
                continue
            event = BehaviouralEvent.model_validate_json(message.value())
            if (event.event_id, message.key()) != expected or message.key() != event.partition_key():
                raise RuntimeError(f"Unexpected event identity or partition key at {position}")
            del receipts[position]
            received += 1
    finally:
        consumer.close()
    print(f"Verified received={received}, missing={len(receipts)}")
    return not receipts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True, help="Existing tenant ID")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--count", type=int, help="Select up to this many customers in ID order (default: 5)")
    selection.add_argument("--customer", help="Select one customer ID within the tenant")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--start", default="2026-12-01T00:00:00Z", help="ISO 8601 timestamp with timezone")
    parser.add_argument("--days", type=float, default=3, help="Positive observation duration in days")
    parser.add_argument("--dry-run", action="store_true", help="Preview up to three events and count the stream")
    parser.add_argument("--verify", action="store_true", help="Consume acknowledged offsets to verify a small workload")
    parser.add_argument("--bootstrap", default=os.getenv("AURA_KAFKA_BOOTSTRAP", "127.0.0.1:19092"))
    parser.add_argument("--topic", default=os.getenv("AURA_KAFKA_RAW_TOPIC", "aura.events.raw"))
    args = parser.parse_args()
    if args.count is not None and args.count < 1 or not math.isfinite(args.days) or args.days <= 0:
        parser.error("Customer count and observation duration must be positive")
    if args.dry_run and args.verify:
        parser.error("--verify requires publication")
    try:
        start = as_utc(datetime.fromisoformat(args.start))
        duration = timedelta(days=args.days)
        events = tenant_events(args, start, duration)
        if args.dry_run:
            count = 0
            for count, event in enumerate(events, 1):
                if count <= 3:
                    print(event.model_dump_json())
            print(f"Dry run generated={count}, delivered=0")
            return 0

        from backend.services.kafka_producer import publish_events

        receipts = {}

        def record_delivery(event, partition, offset):
            receipts[partition, offset] = (event.event_id, event.partition_key())

        result = publish_events(events, args.bootstrap, args.topic, record_delivery if args.verify else None)
        print(json.dumps(asdict(result)))
        if args.verify and not receipts:
            print("Verification requires at least one acknowledged event")
            return 1
        verified = not args.verify or verify_publication(args.bootstrap, args.topic, receipts)
        return 0 if result.failed == 0 and verified else 1
    except (ValueError, OverflowError, RuntimeError, SQLAlchemyError) as exc:
        parser.exit(1, f"Event command failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
