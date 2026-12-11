"""Own the local demo processes and stop them through a per-launch marker."""
import argparse
from base64 import urlsafe_b64encode
import json
import logging
import msvcrt
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
import threading
from pathlib import Path
from time import monotonic
from uuid import uuid4

import requests
from confluent_kafka import Consumer
from confluent_kafka.admin import AdminClient, NewTopic

ROOT = Path(__file__).resolve().parents[1]
RAW, VALIDATED, DLQ = "aura.events.raw", "aura.events.validated", "aura.events.dlq"
START = "2026-11-01T00:00:00Z"
logger = logging.getLogger("aura.demo")


def write_json(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    for attempt in range(8):
        try:
            temporary.replace(path)
            return
        except PermissionError:
            if attempt == 7:
                raise
            threading.Event().wait(0.05)


def http_ready(url):
    try:
        return requests.get(url, timeout=0.6).status_code == 200
    except requests.RequestException:
        return False


def broker_ready(bootstrap):
    try:
        return bool(AdminClient({"bootstrap.servers": bootstrap, "log_level": 0}).list_topics(timeout=0.8).brokers)
    except Exception:
        return False


def port_open(port):
    with socket.socket() as connection:
        connection.settimeout(0.25)
        return connection.connect_ex(("127.0.0.1", port)) == 0


class Demo:
    def __init__(self, args, directory):
        self.args, self.directory = args, directory
        self.stop = threading.Event()
        self.processes, self.threads, self.ready = {}, {}, {}
        self.failures = {}
        self.boot = f"127.0.0.1:{args.kafka_port}"
        self.api = f"http://127.0.0.1:{args.api_port}"
        self.ui = f"http://127.0.0.1:{args.ui_port}"
        launch = uuid4().hex
        self.logs = directory / "logs" / launch
        self.logs.mkdir(parents=True)
        self.marker = directory / f"stop-{launch}"
        self.state = {"status": "starting", "pid": os.getpid(), "launch": launch, "log_directory": str(self.logs),
                      "bootstrap": self.boot, "api_url": self.api, "ui_url": self.ui, "manual_only": args.manual_only,
                      "repository": str(ROOT), "python": sys.executable, "owned_kafka": False}
        self.files = []
        self.persist_state()

    def persist_state(self):
        self.state["processes"] = {name: process.pid for name, process in self.processes.items()}
        self.state["workers"] = {name: {"alive": thread.is_alive(), "ready": self.ready[name].is_set()}
                                 for name, thread in self.threads.items()}
        write_json(self.directory / "state.json", self.state)

    def environment(self):
        os.environ.update(
            AURA_DATABASE_URL=f"sqlite:///{(self.directory / 'app.sqlite').as_posix()}",
            AURA_GRAPH_CHECKPOINT_PATH=str(self.directory / "checkpoints.sqlite"),
            AURA_API_URL=self.api, AURA_KAFKA_BOOTSTRAP=self.boot,
            AURA_KAFKA_RAW_TOPIC=RAW, AURA_MODEL_PATH="ml/artifacts/churn-v1-xgboost.ubj",
            AURA_PREDICTION_THRESHOLD="", AURA_SECRET_KEY=secrets.token_urlsafe(48),
            AURA_LLM_API_KEY="", AURA_LLM_PROVIDER="disabled",
            LANGSMITH_TRACING="false", STREAMLIT_BROWSER_GATHER_USAGE_STATS="false", PYTHONDONTWRITEBYTECODE="1",
        )

    def spawn(self, name, args):
        log = (self.logs / f"{name}.log").open("ab")
        self.files.append(log)
        self.processes[name] = subprocess.Popen(
            args, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        self.persist_state()

    def wait_ready(self, label, check, timeout=65):
        deadline = monotonic() + timeout
        while monotonic() < deadline:
            if self.marker.exists() or self.stop.is_set():
                raise InterruptedError("Stop requested during startup")
            self.check_workers()
            if check():
                return
            self.stop.wait(0.25)
        raise RuntimeError(f"{label} did not become ready; see {self.logs}")

    def check_workers(self):
        if self.failures:
            raise RuntimeError("; ".join(self.failures.values()))
        for name, process in self.processes.items():
            if process.poll() is not None:
                raise RuntimeError(f"{name} exited with {process.returncode}; see {self.logs / (name + '.log')}")

    def kafka(self):
        if broker_ready(self.boot):
            logger.info("Reusing existing Kafka broker at %s", self.boot)
        else:
            for port in (self.args.kafka_port, self.args.controller_port):
                if port_open(port):
                    raise RuntimeError(f"Port {port} is occupied but Kafka metadata is unavailable")
            java_home = os.getenv("AURA_DEMO_JAVA_HOME", "")
            kafka_home = os.getenv("AURA_DEMO_KAFKA_HOME", "")
            java = Path(java_home) / "bin/java.exe"
            kafka = Path(kafka_home)
            lib = kafka / "libs"
            log_config = kafka / "config/log4j2.yaml"
            if not java_home or not kafka_home or not java.is_file() or not lib.is_dir() or not log_config.is_file():
                raise RuntimeError("Kafka is not running; provide valid -JavaHome and -KafkaHome paths to start it")
            config = self.directory / "kafka.properties"
            data = self.directory / "kafka-data"
            content = (ROOT / "scripts/kafka-local.properties").read_text(encoding="utf-8")
            ports = {"19092": self.args.kafka_port, "19093": self.args.controller_port}
            content = re.sub("19092|19093", lambda match: str(ports[match.group()]), content)
            content = content.replace(".runtime/kafka/data", data.as_posix())
            config.write_text(content, encoding="utf-8")
            common = [str(java), "-cp", (lib / "*").as_posix()]
            if not (data / "meta.properties").is_file():
                with (self.logs / "kafka-format.log").open("wb") as log:
                    cluster = urlsafe_b64encode(uuid4().bytes).decode("ascii").rstrip("=")
                    subprocess.run([*common, "kafka.tools.StorageTool", "format", "--standalone",
                                    "-t", cluster, "-c", str(config)], stdout=log, stderr=subprocess.STDOUT,
                                   check=True, timeout=60)
            self.state["owned_kafka"] = True
            self.spawn("kafka", [str(java), "-Xms256m", "-Xmx512m", f"-Dkafka.logs.dir={self.logs}",
                                 f"-Dlog4j2.configurationFile={log_config}", *common[1:], "kafka.Kafka", str(config)])
            self.wait_ready("Kafka broker", lambda: broker_ready(self.boot))
        admin = AdminClient({"bootstrap.servers": self.boot})
        topics = admin.list_topics(timeout=5).topics
        missing = [NewTopic(name, num_partitions=1, replication_factor=1)
                   for name in (RAW, VALIDATED, DLQ) if name not in topics]
        if missing:
            for result in admin.create_topics(missing, request_timeout=10).values():
                result.result(12)

    def seed_group(self, group, topic):
        from confluent_kafka import KafkaError, KafkaException, TopicPartition
        consumer = Consumer({"bootstrap.servers": self.boot, "group.id": group, "enable.auto.commit": False})
        try:
            partitions = consumer.list_topics(topic, timeout=5).topics[topic].partitions
            locations = [TopicPartition(topic, number) for number in partitions]
            deadline = monotonic() + 30
            while True:
                try:
                    missing = [entry for entry in consumer.committed(locations, timeout=5) if entry.offset < 0]
                    for entry in missing:
                        _, entry.offset = consumer.get_watermark_offsets(entry, timeout=5)
                    if missing:
                        for entry in consumer.commit(offsets=missing, asynchronous=False):
                            if entry.error:
                                raise KafkaException(entry.error)
                    return
                except KafkaException as exc:
                    transient = exc.args[0].code() in (
                        KafkaError.COORDINATOR_LOAD_IN_PROGRESS, KafkaError.COORDINATOR_NOT_AVAILABLE,
                        KafkaError.NOT_COORDINATOR, KafkaError._TIMED_OUT,
                    )
                    if not transient or monotonic() >= deadline or self.stop.wait(0.5):
                        raise
        finally:
            consumer.close()

    def worker(self, name, target):
        ready = self.ready[name] = threading.Event()

        def run():
            try:
                target(ready)
                if not self.stop.is_set():
                    self.failures[name] = f"{name} stopped unexpectedly; see supervisor log"
            except Exception as exc:
                logger.exception("%s worker failed", name)
                self.failures[name] = f"{name} failed ({type(exc).__name__}); see supervisor log"

        thread = self.threads[name] = threading.Thread(target=run, name=name, daemon=True)
        thread.start()

    def start_workers(self):
        from datetime import datetime
        from backend.database.session import SessionLocal
        from backend.services.event_analysis import dispatch_pending, queue_validated_event
        from backend.services.kafka_processing import AcknowledgedPublisher, relay_pending, run_consumer

        group_file = self.directory / "groups.json"
        if not group_file.exists():
            suffix = uuid4().hex
            write_json(group_file, {"raw": f"aura-demo-raw-{suffix}", "validated": f"aura-demo-validated-{suffix}"})
        groups = json.loads(group_file.read_text())
        self.state["groups"] = groups
        self.seed_group(groups["raw"], RAW)
        self.seed_group(groups["validated"], VALIDATED)

        def consume(topic, group, ready, **kwargs):
            result = run_consumer(
                self.boot, group, topic, DLQ, SessionLocal, datetime.fromisoformat(START),
                should_stop=self.stop.is_set, on_assignment=ready.set, **kwargs,
            )
            if result.failed:
                raise RuntimeError(f"Kafka worker failed: {result}")
            logger.info("%s worker stopped: %s", topic, result)

        def relay(ready):
            publisher = AcknowledgedPublisher(self.boot)
            while not self.stop.is_set():
                result = relay_pending(SessionLocal, publisher.publish, VALIDATED, should_stop=self.stop.is_set)
                if result.failed:
                    raise RuntimeError(f"Relay failed: {result}")
                ready.set()
                self.stop.wait(0.5)

        def dispatch():
            # Initial dataset import holds the SQLite write lock. The launcher
            # records the tenant after that transaction finishes.
            if not (self.directory / "tenant.json").is_file():
                return
            result = dispatch_pending(SessionLocal, debounce_seconds=2, should_stop=self.stop.is_set)
            if result.failed:
                raise RuntimeError(f"Analysis dispatcher failed: {result}")

        self.worker("raw", lambda ready: consume(RAW, groups["raw"], ready))
        self.worker("relay", relay)
        self.worker("analysis", lambda ready: consume(
            VALIDATED, groups["validated"], ready, persist=queue_validated_event, on_idle=dispatch,
        ))
        self.wait_ready("Kafka workers", lambda: all(flag.is_set() for flag in self.ready.values()))

    def start(self):
        self.environment()
        artifacts = ROOT / "ml/artifacts"
        for name in ("churn-v1-xgboost.ubj", "churn-v1-preprocessor.joblib", "model_metadata.json", "feature_schema.json"):
            if not (artifacts / name).is_file():
                raise RuntimeError(f"Required recovered model artifact missing: {name}")
        for port in (self.args.api_port, self.args.ui_port):
            if port_open(port):
                raise RuntimeError(f"Port {port} belongs to another process; choose a different port")
        with (self.logs / "migrations.log").open("wb") as log:
            subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT,
                           stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
        if not self.args.manual_only:
            self.kafka()
        self.spawn("api", [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1",
                           "--port", str(self.args.api_port)])
        self.wait_ready("FastAPI", lambda: http_ready(f"{self.api}/api/health"))
        self.spawn("streamlit", [sys.executable, "-m", "streamlit", "run", "frontend/app.py",
                                 "--server.port", str(self.args.ui_port), "--server.address", "127.0.0.1",
                                 "--server.headless", "true"])
        self.wait_ready("Streamlit", lambda: http_ready(f"{self.ui}/_stcore/health"))
        if not self.args.manual_only:
            self.start_workers()
        self.state["status"] = "ready"
        self.persist_state()
        while not self.marker.exists() and not self.stop.is_set():
            self.check_workers()
            self.stop.wait(0.5)

    def shutdown(self):
        self.stop.set()
        for thread in self.threads.values():
            thread.join(timeout=18)
        self.state["workers_stopped"] = all(not thread.is_alive() for thread in self.threads.values())
        exits = {}
        for name, process in reversed(list(self.processes.items())):
            if process.poll() is None:
                try:
                    process.send_signal(signal.CTRL_BREAK_EVENT)
                    process.wait(timeout=7)
                except (OSError, subprocess.TimeoutExpired):
                    if process.poll() is None:
                        process.terminate()
                        process.wait(timeout=5)
                    exits[name] = "terminated after graceful wait"
                else:
                    exits[name] = "exited after stop signal"
            else:
                exits[name] = f"already exited ({process.returncode})"
        self.state["shutdown"] = exits
        if self.state["status"] != "failed":
            self.state["status"] = "stopped"
        self.persist_state()
        for log in self.files:
            log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="college")
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--ui-port", type=int, default=8501)
    parser.add_argument("--kafka-port", type=int, default=19092)
    parser.add_argument("--controller-port", type=int, default=19093)
    parser.add_argument("--manual-only", action="store_true")
    args = parser.parse_args()
    ports = [args.api_port, args.ui_port, args.kafka_port, args.controller_port]
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,32}", args.name) or len(set(ports)) != 4 or not all(1 <= p <= 65535 for p in ports):
        parser.error("Use a simple profile name and four distinct valid ports")
    directory = ROOT / ".runtime/demo" / args.name
    directory.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(threadName)s %(levelname)s %(message)s")
    with (directory / "supervisor.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            parser.exit(1, "This demo profile already has a supervisor\n")
        demo = Demo(args, directory)
        try:
            demo.start()
        except InterruptedError:
            pass
        except Exception as exc:
            logger.exception("Demo startup or worker failure")
            demo.state.update(status="failed", error=str(exc))
        finally:
            demo.shutdown()
        return int(demo.state["status"] == "failed" or not demo.state["workers_stopped"])


if __name__ == "__main__":
    raise SystemExit(main())
