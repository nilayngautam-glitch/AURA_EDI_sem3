"""Publish behavioural events and count broker acknowledgements."""
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from time import monotonic

from confluent_kafka import KafkaException, Producer

from .event_contract import BehaviouralEvent

RAW_TOPIC = "aura.events.raw"
LOCAL_BOOTSTRAP = "127.0.0.1:19092"


@dataclass
class PublicationResult:
    generated: int = 0
    delivered: int = 0
    failed: int = 0
    first_error: str | None = None


def publish_events(events: Iterable[BehaviouralEvent], bootstrap: str = LOCAL_BOOTSTRAP,
                   topic: str = RAW_TOPIC,
                   on_delivered: Callable[[BehaviouralEvent, int, int], None] | None = None) -> PublicationResult:
    producer = Producer({
        "bootstrap.servers": bootstrap, "enable.idempotence": True, "acks": "all",
        "delivery.timeout.ms": 10000, "queue.buffering.max.messages": 1000,
    })
    result = PublicationResult()

    def fail(error: object) -> None:
        result.failed += 1
        if result.first_error is None:
            result.first_error = str(error)

    def delivered(error, message, event: BehaviouralEvent) -> None:
        if error is not None:
            fail(error)
            return
        result.delivered += 1
        if on_delivered is not None:
            on_delivered(event, message.partition(), message.offset())

    try:
        for event in events:
            result.generated += 1
            value = event.model_dump_json().encode("utf-8")
            deadline = monotonic() + 12
            while True:
                try:
                    producer.produce(
                        topic, key=event.partition_key(), value=value,
                        on_delivery=lambda error, message, item=event: delivered(error, message, item),
                    )
                    break
                except BufferError as exc:
                    if monotonic() >= deadline:
                        fail(exc)
                        break
                    producer.poll(0.2)
                except KafkaException as exc:
                    fail(exc)
                    break
            producer.poll(0)
    finally:
        outstanding = producer.flush(12)
        if outstanding:
            result.failed += outstanding
            if result.first_error is None:
                result.first_error = f"{outstanding} records lacked a delivery acknowledgement before shutdown"
    return result
