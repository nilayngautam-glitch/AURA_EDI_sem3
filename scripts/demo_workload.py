"""Publish or inspect the disposable local review workload."""
import argparse
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event
from time import monotonic

from sqlalchemy import func, select

from scripts.demo_supervisor import ROOT, START, broker_ready, http_ready, write_json


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def wait_raw_offsets(bootstrap, group, next_offsets, deadline):
    from confluent_kafka import Consumer, TopicPartition
    from scripts.demo_supervisor import RAW

    consumer = Consumer({"bootstrap.servers": bootstrap, "group.id": group, "enable.auto.commit": False})
    try:
        partitions = [TopicPartition(RAW, partition) for partition in next_offsets]
        while monotonic() < deadline:
            committed = consumer.committed(partitions, timeout=2)
            if all(item.error is None and item.offset >= next_offsets[item.partition] for item in committed):
                print("Raw consumer committed through the published offsets.")
                return
            Event().wait(0.5)
    finally:
        consumer.close()
    raise RuntimeError("Timed out waiting for raw offset commits. Check the supervisor log.")


def status(directory, state):
    from backend.database.session import SessionLocal
    from backend.services.event_visibility import pipeline_summary

    print(f"Profile: {directory.name} | Supervisor: {state['status']} (PID {state['pid']})")
    print(f"FastAPI HTTP health: {http_ready(state['api_url'] + '/api/health')}")
    print(f"Streamlit HTTP health: {http_ready(state['ui_url'] + '/_stcore/health')}")
    print(f"Kafka broker metadata: {broker_ready(state['bootstrap'])}")
    print("Worker assignment/startup state:", json.dumps(state.get("workers", {})))
    tenant_file = directory / "tenant.json"
    if tenant_file.exists() and (directory / "app.sqlite").exists():
        with SessionLocal() as db:
            summary = pipeline_summary(db, read_json(tenant_file)["id"])
        print(json.dumps({key: summary[key] for key in (
            "outbox_pending", "customers_waiting_for_analysis", "last_seen",
        )}, indent=2))
    if state.get("error"):
        print("Supervisor error:", state["error"])
    print("Service logs:", state["log_directory"])
    for log in sorted(directory.glob("supervisor-*.log"), key=lambda path: path.stat().st_mtime, reverse=True)[:1]:
        print("Supervisor log:", log)
        recent = [line for line in log.read_text(encoding="utf-8", errors="replace").splitlines()
                  if " ERROR " in line or " failed " in line]
        for line in recent[-3:]:
            print(line)


def run(directory, state, replay, customer_id, days, timeout):
    from backend.agents.strategy import latest_executions
    from backend.database.models import AnalysisRun, Customer, CustomerEvent, EventOutbox, Recommendation, Tenant, ValidatedEventReceipt
    from backend.database.session import SessionLocal
    from backend.mcia.optimizer import rank_actions
    from backend.services.kafka_producer import publish_events
    from backend.services.nhpp_simulator import simulate_customer
    from ml.inference.predict import ChurnPredictor

    workers = state.get("workers", {})
    if (state["status"] != "ready" or state["manual_only"]
            or not all(workers.get(name, {}).get("ready") and workers[name].get("alive")
                       for name in ("raw", "relay", "analysis"))
            or not http_ready(state["api_url"] + "/api/health")
            or not http_ready(state["ui_url"] + "/_stcore/health") or not broker_ready(state["bootstrap"])):
        raise RuntimeError("Streaming demo is not ready. Run scripts/demo_status.ps1 and inspect its logs.")

    tenant = read_json(directory / "tenant.json")["id"]
    path = directory / "workload.json"
    previous = read_json(path) if path.exists() else None
    if replay:
        if not previous or previous["tenant"] != tenant:
            raise RuntimeError("There is no recorded workload for this tenant to replay")
        batch = previous
        customer_id = batch["customer"]
    else:
        if previous and not previous.get("finished"):
            raise RuntimeError("The previous workload did not complete. Use -Replay to retry its original events.")
        with SessionLocal() as db:
            customer = db.scalar(select(Customer).where(Customer.tenant_id == tenant, Customer.customer_id == customer_id))
            if customer is None:
                raise RuntimeError(f"Customer {customer_id} is missing from the demo tenant")
            active = db.scalar(select(AnalysisRun.id).where(
                AnalysisRun.tenant_id == tenant, AnalysisRun.customer_pk == customer.id,
                AnalysisRun.status.in_(("running", "pending_approval")),
            ).limit(1))
            if active:
                print(f"Customer {customer_id} already has active analysis {active}. Review all pending actions in Retention center.")
                return
            settings = db.get(Tenant, tenant).settings_json or {}
            features = customer.features
            risk = ChurnPredictor().predict(customer_id, features)
            if not risk["predicted_churn"]:
                raise RuntimeError(f"Customer {customer_id} is below the active model threshold. Select another demo customer.")
            if not rank_actions(features, settings.get("mcia_weights"), prediction=risk, tenant_settings=settings,
                                last_executions=latest_executions(db, tenant, customer.id, settings)):
                raise RuntimeError(f"Customer {customer_id} has no eligible actions under the current policy")
            last_event = db.scalar(select(func.max(CustomerEvent.timestamp)).where(
                CustomerEvent.tenant_id == tenant, CustomerEvent.customer_pk == customer.id,
                CustomerEvent.provenance == "kafka:aura.nhpp",
            ))
            start = datetime.fromisoformat(previous["end"] if previous else START)
            if last_event is not None:
                start = max(start, last_event.replace(tzinfo=start.tzinfo) + timedelta(microseconds=1))
            batch = {"tenant": tenant, "customer": customer_id, "features": features, "seed": 42,
                     "start": start.isoformat(), "end": (start + timedelta(days=days)).isoformat(),
                     "baseline_prediction": risk["churn_probability"], "finished": False}

    start, end = datetime.fromisoformat(batch["start"]), datetime.fromisoformat(batch["end"])
    events = list(simulate_customer(tenant, customer_id, batch["features"], start, end - start, batch["seed"]))
    if not events:
        raise RuntimeError("The chosen period yielded no events. Use a longer observation window.")
    if not replay:
        write_json(path, batch)
    print(f"{'Replay' if replay else 'New workload'}: {customer_id}, UTC window {start.isoformat()} to {end.isoformat()}", flush=True)
    next_offsets = {}

    def received(_event, partition, offset):
        next_offsets[partition] = max(next_offsets.get(partition, 0), offset + 1)

    result = publish_events(events, state["bootstrap"], on_delivered=received)
    print(f"Generated {result.generated}, broker acknowledged {result.delivered}, failed {result.failed}.", flush=True)
    if result.failed:
        raise RuntimeError(f"Kafka publication failed: {result.first_error}. Use -Replay to retry the same IDs.")
    ids = [str(event.event_id) for event in events]
    deadline = monotonic() + timeout
    wait_raw_offsets(state["bootstrap"], state["groups"]["raw"], next_offsets, deadline)
    ledger = published = 0
    receipts = []
    while monotonic() < deadline:
        with SessionLocal() as db:
            ledger = db.scalar(select(func.count()).select_from(CustomerEvent).where(
                CustomerEvent.tenant_id == tenant, CustomerEvent.id.in_(ids),
            ))
            published = db.scalar(select(func.count()).select_from(EventOutbox).join(CustomerEvent)
                                  .where(CustomerEvent.tenant_id == tenant, EventOutbox.event_id.in_(ids),
                                         EventOutbox.published_at.is_not(None)))
            receipts = db.execute(select(ValidatedEventReceipt.event_id, ValidatedEventReceipt.analysis_run_id)
                                  .join(CustomerEvent).where(CustomerEvent.tenant_id == tenant,
                                                             ValidatedEventReceipt.event_id.in_(ids))).all()
            linked = {row.analysis_run_id for row in receipts if row.analysis_run_id}
            if ledger == published == len(receipts) == len(ids) and linked:
                runs = db.scalars(select(AnalysisRun).where(AnalysisRun.tenant_id == tenant, AnalysisRun.id.in_(linked))).all()
                ready = [run for run in runs if not (run.result or {}).get("dispatch_pending")]
                if any(run.status == "failed" for run in ready):
                    raise RuntimeError(f"An analysis failed. Check History and the supervisor log in {directory}.")
                if ready:
                    print(f"Ledger {ledger}; published outbox {published}; validated receipts {len(receipts)}.")
                    updated = db.scalar(select(Customer.features).where(Customer.tenant_id == tenant, Customer.customer_id == customer_id))
                    print("Changed model features:", ", ".join(key for key in updated if updated[key] != batch["features"].get(key)) or "none")
                    for run in ready:
                        prediction = (run.result or {}).get("prediction", {})
                        recommendations = db.scalars(select(Recommendation).where(
                            Recommendation.tenant_id == tenant, Recommendation.analysis_run_id == run.id,
                        )).all()
                        print(f"Analysis {run.id}: {run.status}")
                        if prediction:
                            print(f"Churn probability {prediction['churn_probability']:.2%}, {prediction['risk_level']}, "
                                  f"threshold {prediction['decision_threshold']:.2f}")
                        for recommendation in sorted(recommendations, key=lambda rec: -rec.mcia["mcia_score"]):
                            print(f"  {recommendation.action_name} | utility {recommendation.mcia['mcia_score']:.4f} | {recommendation.status}")
                    if any(row.analysis_run_id is None for row in receipts):
                        print("Some receipts are queued behind the active review.")
                    write_json(path, {**batch, "finished": True})
                    print(f"Open {state['ui_url']}, then Customer profile or Retention center. A human must review actions.")
                    return
        Event().wait(0.5)
    raise RuntimeError(f"Timed out waiting for analysis: ledger={ledger}, published={published}, receipts={len(receipts)}. "
                       "Check status and finish any pending review before replaying.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="college")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--customer", default="CUST_04562")
    parser.add_argument("--days", type=int, choices=range(31, 61), default=35, metavar="31-60")
    parser.add_argument("--timeout", type=int, choices=range(1, 301), default=90, metavar="1-300")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,32}", args.name):
        parser.error("Invalid demo name")
    directory = ROOT / ".runtime/demo" / args.name
    os.environ.update(AURA_DATABASE_URL=f"sqlite:///{(directory / 'app.sqlite').as_posix()}",
                      AURA_MODEL_PATH="ml/artifacts/churn-v1-xgboost.ubj", AURA_PREDICTION_THRESHOLD="")
    try:
        state = read_json(directory / "state.json")
        if args.status:
            status(directory, state)
        else:
            run(directory, state, args.replay, args.customer, args.days, args.timeout)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"Demo command failed: {exc}\n")


if __name__ == "__main__":
    main()
