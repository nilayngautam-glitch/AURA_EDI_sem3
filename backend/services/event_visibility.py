"""Tenant-scoped read models for streaming visibility."""
import os
from datetime import timedelta

from sqlalchemy import case, func, select

from backend.database.models import (
    ActionExecution, AnalysisRun, CustomerEvent, CustomerStreamState, EventOutbox,
    Recommendation, ValidatedEventReceipt,
)
from .event_contract import FEATURE_BY_EVENT
from .event_ingestion import STREAM_PROVENANCE, WINDOWS, _database_utc


def iso_utc(value):
    return _database_utc(value).isoformat() if value is not None else None


def broker_connectivity() -> str:
    try:
        from confluent_kafka.admin import AdminClient
        bootstrap = os.getenv("AURA_KAFKA_BOOTSTRAP", "127.0.0.1:19092")
        metadata = AdminClient({"bootstrap.servers": bootstrap, "log_level": 0}).list_topics(timeout=0.8)
        return "reachable" if metadata.brokers else "unreachable"
    except ImportError:
        return "unavailable"
    except Exception:
        return "unreachable"


def pipeline_summary(db, tenant_id: str) -> dict:
    scope = (CustomerEvent.tenant_id == tenant_id, CustomerEvent.provenance == STREAM_PROVENANCE)
    kinds = dict(db.execute(select(CustomerEvent.event_type, func.count()).where(*scope)
                            .group_by(CustomerEvent.event_type)).all())
    customers = db.scalar(select(func.count(func.distinct(CustomerEvent.customer_pk))).where(*scope))
    pending, published, ingested_at, published_at = db.execute(
        select(func.count(case((EventOutbox.published_at.is_(None), 1))),
               func.count(EventOutbox.published_at), func.max(EventOutbox.created_at), func.max(EventOutbox.published_at))
        .join(CustomerEvent, CustomerEvent.id == EventOutbox.event_id).where(*scope)
    ).one()
    receipts, waiting, received_at = db.execute(
        select(func.count(), func.count(func.distinct(case((
            ValidatedEventReceipt.eligible.is_(True) & ValidatedEventReceipt.analysis_run_id.is_(None),
            CustomerEvent.customer_pk,
        )))), func.max(ValidatedEventReceipt.received_at))
        .join(CustomerEvent, CustomerEvent.id == ValidatedEventReceipt.event_id).where(*scope)
    ).one()
    completed, analysis_at = db.execute(
        select(func.count(case((AnalysisRun.status.in_(("completed", "completed_no_recommendations")), 1))),
               func.max(AnalysisRun.created_at)).where(
            AnalysisRun.tenant_id == tenant_id, AnalysisRun.result["origin"].as_string() == "event_driven",
        )
    ).one()
    return {
        "accepted_events": sum(kinds.values()), "events_by_type": kinds, "affected_customers": customers,
        "outbox_pending": pending, "outbox_published": published, "validated_receipts": receipts,
        "customers_waiting_for_analysis": waiting, "completed_event_analyses": completed,
        "pending_recommendations": db.scalar(select(func.count()).select_from(Recommendation).where(
            Recommendation.tenant_id == tenant_id, Recommendation.status == "pending_approval")),
        "simulated_executions": db.scalar(select(func.count()).select_from(ActionExecution).where(
            ActionExecution.tenant_id == tenant_id, ActionExecution.simulated.is_(True), ActionExecution.status == "executed")),
        "last_seen": {"ingestion": iso_utc(ingested_at), "relay": iso_utc(published_at),
                      "validated_worker": iso_utc(received_at), "analysis": iso_utc(analysis_at)},
    }


def customer_stream(db, customer, limit: int = 100) -> dict:
    scope = (CustomerEvent.tenant_id == customer.tenant_id, CustomerEvent.customer_pk == customer.id,
             CustomerEvent.provenance == STREAM_PROVENANCE)
    rows = db.scalars(select(CustomerEvent).where(*scope)
                      .order_by(CustomerEvent.timestamp.desc(), CustomerEvent.id).limit(limit)).all()
    events = [
        {"event_id": row.id, "event_type": row.event_type, "timestamp": iso_utc(row.timestamp),
         "source": "aura.nhpp", "provenance": "Kafka ledger (synthetic NHPP)",
         "indicator": FEATURE_BY_EVENT.get(row.event_type), "payload": {"feature": FEATURE_BY_EVENT.get(row.event_type)}}
        for row in rows
    ]
    state = db.get(CustomerStreamState, customer.id)
    start = _database_utc(state.observation_start) if state else None
    watermark = _database_utc(state.watermark) if state and state.watermark else None
    coverage = watermark - start if watermark is not None else timedelta(0)
    feature_sources = {feature: "stream_window" if coverage >= window else "imported_baseline"
                       for feature, window in WINDOWS.values() if feature in customer.features}
    if "last_activity_days" in customer.features:
        has_login = coverage >= timedelta(days=30) and db.scalar(select(CustomerEvent.id).where(
            *scope, CustomerEvent.event_type == "login", CustomerEvent.timestamp >= start,
            CustomerEvent.timestamp <= watermark,
        ).limit(1))
        feature_sources["last_activity_days"] = "stream_window" if has_login else "imported_baseline"
    return {
        "items": events, "count": db.scalar(select(func.count()).select_from(CustomerEvent).where(*scope)),
        "observation_start": iso_utc(start), "watermark": iso_utc(watermark), "feature_sources": feature_sources,
        "provenance": "Persisted Kafka ledger events generated by the synthetic NHPP simulator.",
    }
