"""Create the AURA Kafka topics and verify one message on a dedicated smoke topic."""
import argparse
from time import monotonic
from uuid import uuid4

from confluent_kafka import Consumer, KafkaError, Producer, TopicPartition
from confluent_kafka.admin import AdminClient, NewTopic

EVENT_TOPICS = ("aura.events.raw", "aura.events.validated", "aura.events.dlq")
SMOKE_TOPIC = "aura.kafka.smoke"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", default="127.0.0.1:19092")
    args = parser.parse_args()
    config = {"bootstrap.servers": args.bootstrap}
    topics = (*EVENT_TOPICS, SMOKE_TOPIC)
    admin = AdminClient(config)
    existing = admin.list_topics(timeout=10).topics
    missing = [NewTopic(name, num_partitions=1, replication_factor=1) for name in topics if name not in existing]
    if missing:
        for future in admin.create_topics(missing, request_timeout=10).values():
            future.result()
    print("Kafka topics available:", ", ".join(topics), flush=True)

    probe = uuid4().hex.encode("ascii")
    delivery = []
    producer = Producer({**config, "enable.idempotence": True, "delivery.timeout.ms": 10000})
    producer.produce(SMOKE_TOPIC, key=probe, value=probe, on_delivery=lambda error, message: delivery.append((error, message)))
    if producer.flush(12) or not delivery:
        raise RuntimeError("Kafka did not acknowledge the smoke message")
    error, sent = delivery[0]
    if error is not None:
        raise RuntimeError(f"Kafka delivery failed: {error}")

    consumer = Consumer({**config, "group.id": f"aura-smoke-{probe.decode()}", "enable.auto.commit": False})
    try:
        consumer.assign([TopicPartition(SMOKE_TOPIC, sent.partition(), sent.offset())])
        deadline = monotonic() + 10
        while monotonic() < deadline:
            received = consumer.poll(1)
            if received is None:
                continue
            if received.error():
                if received.error().code() == KafkaError._PARTITION_EOF:
                    continue
                raise RuntimeError(f"Kafka consume failed: {received.error()}")
            if (received.offset(), received.key(), received.value()) != (sent.offset(), probe, probe):
                raise RuntimeError("Kafka returned a different record from the acknowledged offset")
            print(f"Kafka round trip passed at partition {sent.partition()}, offset {sent.offset()}")
            return
        raise RuntimeError("The acknowledged Kafka message was not consumed before the deadline")
    finally:
        consumer.close()


if __name__ == "__main__":
    main()
