"""Kafka offset discipline and acknowledged publication for ingestion workers."""
import hashlib
import json
import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass
from time import monotonic

from confluent_kafka import Consumer, KafkaException, Producer
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from backend.database.models import EventOutbox, utcnow
from .event_ingestion import Outcome, RejectedEvent, decode_event, persist_event

logger = logging.getLogger(__name__)


class AcknowledgedPublisher:
    def __init__(self, bootstrap: str):
        self.producer = Producer({
            "bootstrap.servers": bootstrap, "acks": "all",
            "enable.idempotence": True, "delivery.timeout.ms": 10000,
        })

    def publish(self, topic: str, key: bytes, payload: dict) -> None:
        deliveries = []
        value = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self.producer.produce(topic, key=key, value=value, on_delivery=lambda error, _: deliveries.append(error))
        if self.producer.flush(12) or not deliveries:
            raise TimeoutError("Kafka publication was not acknowledged")
        if deliveries[0] is not None:
            raise KafkaException(deliveries[0])


def process_message(message, consumer, publish: Callable, session_factory, observation_start, dlq_topic: str,
                    *, persist=persist_event) -> Outcome:
    try:
        event = decode_event(message.value(), message.key())
        outcome = persist(session_factory, event, observation_start)
    except RejectedEvent as exc:
        origin = {"topic": message.topic(), "partition": message.partition(), "offset": message.offset()}
        raw = message.value()
        publish(dlq_topic, f"{origin['topic']}:{origin['partition']}:{origin['offset']}".encode(), {
            "schema_version": "1", "reason": str(exc), "origin": origin,
            "value_sha256": hashlib.sha256(raw).hexdigest() if raw is not None else None,
            "value_bytes": len(raw) if raw is not None else None,
        })
        outcome = Outcome.REJECTED

    offsets = consumer.commit(message=message, asynchronous=False)
    for offset in offsets:
        if offset.error is not None:
            raise KafkaException(offset.error)
    return outcome


@dataclass
class ConsumerResult:
    accepted: int = 0
    duplicate: int = 0
    rejected: int = 0
    failed: int = 0


def run_consumer(bootstrap, group, topic, dlq_topic, session_factory, observation_start,
                 *, limit=None, idle_timeout=None, offset_reset="latest", should_stop=lambda: False,
                 persist=persist_event, on_assignment=None, on_idle=None) -> ConsumerResult:
    consumer = Consumer({
        "bootstrap.servers": bootstrap, "group.id": group, "enable.auto.commit": False,
        "enable.auto.offset.store": False, "auto.offset.reset": offset_reset,
    })
    result = ConsumerResult()

    def assigned(_consumer, partitions):
        logger.info("Event consumer assigned group=%s topic=%s partitions=%s",
                    group, topic, [partition.partition for partition in partitions])
        if partitions and on_assignment:
            on_assignment()

    try:
        publisher = AcknowledgedPublisher(bootstrap)
        consumer.subscribe([topic], on_assign=assigned)
        handled = 0
        last_message = monotonic()
        while (limit is None or handled < limit) and not should_stop():
            if idle_timeout is not None and monotonic() - last_message >= idle_timeout:
                break
            message = consumer.poll(0.5)
            if message is None:
                if on_idle and not should_stop():
                    on_idle()
                continue
            last_message = monotonic()
            if message.error():
                raise KafkaException(message.error())
            try:
                outcome = process_message(message, consumer, publisher.publish, session_factory,
                                          observation_start, dlq_topic, persist=persist)
            except Exception:
                logger.error("Uncommitted event record topic=%s partition=%s offset=%s",
                             message.topic(), message.partition(), message.offset())
                raise
            setattr(result, outcome.value, getattr(result, outcome.value) + 1)
            logger.info("Event record outcome=%s topic=%s partition=%s offset=%s",
                        outcome.value, message.topic(), message.partition(), message.offset())
            handled += 1
    except Exception as exc:
        result.failed += 1
        logger.error("Event worker stopped for retry error_type=%s counts=%s", type(exc).__name__, asdict(result))
    finally:
        consumer.close()
    return result


@dataclass
class RelayResult:
    attempted: int = 0
    acknowledged: int = 0
    published: int = 0
    failed: int = 0


def relay_pending(session_factory, publish: Callable, topic: str, limit: int = 100,
                  should_stop=lambda: False) -> RelayResult:
    result = RelayResult()
    try:
        with session_factory() as db:
            pending = db.scalars(select(EventOutbox.event_id)
                                 .where(EventOutbox.published_at.is_(None))
                                 .order_by(EventOutbox.created_at, EventOutbox.event_id).limit(limit)).all()
    except SQLAlchemyError as exc:
        result.failed = 1
        logger.error("Outbox query failed for retry error_type=%s", type(exc).__name__)
        return result
    for event_id in pending:
        if should_stop():
            break
        try:
            with session_factory.begin() as db:
                row = db.get(EventOutbox, event_id)
                if row is None or row.published_at is not None:
                    continue
                row.attempts += 1
                row.last_attempt_at = utcnow()
                key, payload = row.partition_key.encode("utf-8"), row.payload
            result.attempted += 1
            try:
                publish(topic, key, payload)
            except Exception as exc:
                with session_factory.begin() as db:
                    row = db.get(EventOutbox, event_id)
                    if row is not None and row.published_at is None:
                        row.last_error = type(exc).__name__
                raise
            result.acknowledged += 1
            with session_factory.begin() as db:
                row = db.get(EventOutbox, event_id)
                if row is not None:
                    row.published_at = utcnow()
                    row.last_error = None
        except Exception as exc:
            result.failed += 1
            logger.error("Outbox relay stopped for retry event_id=%s error_type=%s", event_id, type(exc).__name__)
            break
        result.published += 1
        logger.info("Outbox published event_id=%s", event_id)
    return result
