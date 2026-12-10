"""Run AURA's raw consumer or transactional outbox relay."""
import argparse
import json
import logging
import os
import signal
from dataclasses import asdict
from datetime import datetime
from threading import Event

from backend.database.session import SessionLocal
from backend.services.event_contract import as_utc
from backend.services.kafka_processing import AcknowledgedPublisher, relay_pending, run_consumer
from backend.services.kafka_producer import LOCAL_BOOTSTRAP, RAW_TOPIC


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", default=os.getenv("AURA_KAFKA_BOOTSTRAP", LOCAL_BOOTSTRAP))
    commands = parser.add_subparsers(dest="worker", required=True)
    raw = commands.add_parser("consume")
    raw.add_argument("--group", default="aura-event-ingestion")
    raw.add_argument("--topic", default=os.getenv("AURA_KAFKA_RAW_TOPIC", RAW_TOPIC))
    raw.add_argument("--dlq-topic", default="aura.events.dlq")
    raw.add_argument("--observation-start", required=True, help="UTC-compatible ISO timestamp for stream feature coverage")
    raw.add_argument("--offset-reset", choices=("latest", "earliest"), default="latest")
    raw.add_argument("--limit", type=int, help="Stop after this many committed records")
    raw.add_argument("--idle-timeout", type=float, help="Stop after this many idle seconds")
    relay = commands.add_parser("relay")
    relay.add_argument("--topic", default="aura.events.validated")
    relay.add_argument("--batch-size", type=int, default=100)
    relay.add_argument("--once", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    if args.worker == "consume":
        if args.topic == args.dlq_topic:
            parser.error("The raw and dead-letter topics must be different")
        if (args.limit is not None and args.limit < 1) or (args.idle_timeout is not None and args.idle_timeout <= 0):
            parser.error("The limit and idle timeout must be positive")
        try:
            observation_start = as_utc(datetime.fromisoformat(args.observation_start))
        except ValueError:
            parser.error("--observation-start requires a timezone-aware ISO timestamp")
        result = run_consumer(
            args.bootstrap, args.group, args.topic, args.dlq_topic, SessionLocal, observation_start,
            limit=args.limit, idle_timeout=args.idle_timeout, offset_reset=args.offset_reset, should_stop=stop.is_set,
        )
        print(json.dumps(asdict(result)), flush=True)
        return int(result.failed != 0)

    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    publisher = AcknowledgedPublisher(args.bootstrap)
    while not stop.is_set():
        result = relay_pending(SessionLocal, publisher.publish, args.topic, args.batch_size, stop.is_set)
        if args.once or result.attempted or result.failed:
            print(json.dumps(asdict(result)), flush=True)
        if result.failed or args.once:
            return int(result.failed != 0)
        if result.attempted < args.batch_size:
            stop.wait(1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
