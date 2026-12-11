"""Real Kafka through an authorized human decision and simulated execution."""
import json
import os
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from backend.database.models import ActionExecution, AnalysisRun, AuditLog, Base, Customer, CustomerEvent, Prediction, Tenant, User
from backend.database.session import build_engine, get_db
from backend.main import app
from backend.security.auth import issue_token
from backend.services.event_analysis import SERVICE_ID, _claim, dispatch_pending, queue_validated_event
from backend.services.nhpp_simulator import simulate_customer
from ml.inference.predict import ChurnPredictor, ROOT


def test_real_kafka_to_human_approval(tmp_path, monkeypatch):
    bootstrap = os.getenv("AURA_TEST_KAFKA")
    if not bootstrap:
        pytest.skip("Set AURA_TEST_KAFKA to run the real broker verification")
    kafka = pytest.importorskip("confluent_kafka")
    from backend.services.kafka_processing import AcknowledgedPublisher, relay_pending, run_consumer
    from backend.services.kafka_producer import publish_events

    engine = build_engine(f"sqlite:///{tmp_path / 'analysis.sqlite'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    def override_db():
        with sessions() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override_db)
    raw, validated, dlq = "aura.events.raw", "aura.events.validated", "aura.events.dlq"
    suffix = uuid4().hex
    raw_group, validated_group = f"aura-task4-raw-{suffix}", f"aura-task4-validated-{suffix}"
    start = datetime(2026, 11, 1, tzinfo=UTC)

    def seed_group(topic, group):
        consumer = kafka.Consumer({"bootstrap.servers": bootstrap, "group.id": group, "enable.auto.commit": False})
        try:
            metadata = consumer.list_topics(topic, timeout=5).topics[topic]
            assert metadata.error is None
            offsets = []
            for partition in metadata.partitions:
                cursor = kafka.TopicPartition(topic, partition)
                _, cursor.offset = consumer.get_watermark_offsets(cursor, timeout=5)
                offsets.append(cursor)
            assert all(offset.error is None for offset in consumer.commit(offsets=offsets, asynchronous=False))
        finally:
            consumer.close()

    def consume(topic, group, count, **options):
        return run_consumer(bootstrap, group, topic, dlq, sessions, start,
                            limit=count, idle_timeout=25, **options)

    def signup(client, label):
        response = client.post("/api/auth/signup", json={
            "email": f"{label}-{suffix}@example.test", "password": "correct horse battery",
            "full_name": f"Demo {label}", "organization_name": f"Demo {label}",
        })
        assert response.status_code == 201, response.text
        body = response.json()
        return body["tenant"]["id"], {"Authorization": f"Bearer {body['access_token']}"}

    publisher = AcknowledgedPublisher(bootstrap)
    seed_group(raw, raw_group)
    seed_group(validated, validated_group)
    predictor = ChurnPredictor()
    dataset = pd.read_csv(ROOT / "data/raw/AURA_Synthetic_Test.csv")
    highest = predictor.model.predict_proba(dataset[predictor.features])[:, 1].argmax()
    customer_row = dataset.iloc[highest]
    customer_id = customer_row.customer_id
    features = json.loads(customer_row[predictor.features].to_json())
    baseline = predictor.predict(customer_id, features)
    assert baseline["predicted_churn"]

    try:
        with TestClient(app) as client:
            tenant, owner = signup(client, "owner")
            _, outside = signup(client, "outside")
            customer_pk = str(uuid4())
            with sessions.begin() as db:
                db.add(Customer(id=customer_pk, tenant_id=tenant, customer_id=customer_id,
                                features=features, segment=features["customer_segment"]))
            duration = timedelta(days=35)
            events = list(simulate_customer(tenant, customer_id, features, start, duration, 42))
            assert events
            assert publish_events(events, bootstrap).delivered == len(events)
            ingestion = consume(raw, raw_group, len(events))
            assert (ingestion.accepted, ingestion.failed) == (len(events), 0)
            with sessions() as db:
                latest = db.get(Customer, customer_pk).features
            assert latest != features
            expected = predictor.predict(customer_id, latest)
            assert expected["predicted_churn"]
            assert relay_pending(sessions, publisher.publish, validated, limit=500).published == len(events)
            # A relay replay and a broker record that conflicts with persisted evidence.
            assert publish_events(events[:3], bootstrap, validated).delivered == 3
            publisher.publish(validated, events[0].partition_key(), {
                **events[0].model_dump(mode="json"), "customer_id": "wrong-customer",
            })
            received = consume(validated, validated_group, len(events) + 4, persist=queue_validated_event)
            assert (received.accepted, received.duplicate, received.rejected, received.failed) == (len(events), 3, 1, 0)

            # Simulate restart after linking the queue to a durable run.
            run_id, recovered = _claim(sessions, timedelta(0))
            assert not recovered
            launched = dispatch_pending(sessions)
            assert (launched.created, launched.recovered, launched.pending_approval, launched.failed) == (0, 1, 1, 0)
            response = client.get(f"/api/analysis/{run_id}", headers=owner)
            assert response.status_code == 200
            run = response.json()
            assert run["status"] == "pending_approval"
            assert run["result"]["origin"] == "event_driven"
            actual = run["result"]["prediction"]
            assert actual["churn_probability"] == pytest.approx(expected["churn_probability"], abs=1e-7)
            assert actual["model_version"] == expected["model_version"] and actual["decision_threshold"] == expected["decision_threshold"]
            event_ids = {str(event.event_id) for event in events}
            assert set(run["result"]["trigger_event_ids"]) == event_ids
            evidence = {ref for item in run["result"]["diagnose"]["items"] for ref in item["relevant_events"]}
            assert evidence and evidence <= event_ids
            assert any("Ingested NHPP" in item["signal"] for item in run["result"]["detect"]["signals"])
            recommendations = run["result"]["strategy"]
            assert len(recommendations) >= 2
            with sessions() as db:
                assert db.scalar(select(func.count()).select_from(CustomerEvent)) == len(events)
                assert db.scalar(select(func.count()).select_from(Prediction)) == 1
                assert db.scalar(select(func.count()).select_from(ActionExecution)) == 0
                worker = db.get(User, SERVICE_ID)
                assert not worker.is_active
                token = issue_token(worker, db.get(Tenant, tenant), {"OWNER"})

            # New NHPP evidence arrives while the first analysis awaits review.
            extended = simulate_customer(tenant, customer_id, features, start, duration + timedelta(days=15), 42)
            new_event = next(event for event in extended if event.timestamp >= start + duration)
            assert publish_events([new_event], bootstrap).delivered == 1
            assert consume(raw, raw_group, 1).accepted == 1
            assert relay_pending(sessions, publisher.publish, validated).published == 1
            assert consume(validated, validated_group, 1, persist=queue_validated_event).accepted == 1
            assert dispatch_pending(sessions).created == 0

            first = recommendations[0]["recommendation_id"]
            approve = f"/api/recommendations/{first}/approve"
            execute = f"/api/recommendations/{first}/execute"
            assert client.post(execute, headers=owner).status_code == 409
            assert client.post(approve, headers=outside, json={"note": "Cross-tenant probe"}).status_code == 404
            assert client.post(approve, headers={"Authorization": f"Bearer {token}"}, json={}).status_code == 401
            outcome = client.post(approve, headers=owner, json={"note": "Authorized demo"})
            assert outcome.status_code == 200, outcome.text
            assert outcome.json()["execution"]["simulated"]
            assert client.post(approve, headers=owner, json={}).status_code == 409
            assert client.post(execute, headers=owner).json()["idempotent_replay"]
            for recommendation in recommendations[1:]:
                item = recommendation["recommendation_id"]
                response = client.post(f"/api/recommendations/{item}/reject", headers=owner, json={})
                assert response.status_code == 200 and response.json()["execution"] is None
            assert client.get(f"/api/analysis/{run_id}", headers=owner).json()["status"] == "completed"
            with sessions() as db:
                assert db.scalar(select(func.count()).select_from(ActionExecution)) == 1
                assert db.scalar(select(func.count()).select_from(AuditLog)
                                 .where(AuditLog.action == "recommendation.simulated_execution")) == 1
            follow_up = dispatch_pending(sessions)
            assert (follow_up.created, follow_up.pending_approval, follow_up.failed) == (1, 1, 0)
            with sessions() as db:
                assert db.scalar(select(func.count()).select_from(AnalysisRun)) == 2
                assert db.scalar(select(func.count()).select_from(ActionExecution)) == 1
            print(json.dumps({
                "customer": customer_id, "initial_model_probability": baseline["churn_probability"],
                "initial_validated": asdict(received), "first_dispatch": asdict(launched),
                "prediction": actual, "recommendations": [item["id"] for item in recommendations],
                "approved": 1, "rejected": len(recommendations) - 1, "simulated_executions": 1,
                "new_validated": 1, "follow_up": asdict(follow_up),
            }))
    finally:
        engine.dispose()
