"""Durable, tenant-scoped scheduling for validated Kafka events."""
import logging
import sqlite3
from dataclasses import dataclass
from datetime import UTC, timedelta
from uuid import uuid4

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError

from backend.agents.schemas import AnalysisStart
from backend.database.models import (
    AnalysisRun, AuditLog, Customer, CustomerEvent, CustomerStreamState, EventOutbox,
    Recommendation, Tenant, User, ValidatedEventReceipt, utcnow,
)
from .event_contract import BehaviouralEvent
from .event_ingestion import Outcome, RejectedEvent, STREAM_PROVENANCE

logger = logging.getLogger(__name__)
SERVICE_ID = "404e1a70-22c9-4db3-98d5-c327c14ca615"
ACTIVE_STATUSES = ("running", "pending_approval")


def queue_validated_event(session_factory, event: BehaviouralEvent, _observation_start=None) -> Outcome:
    """Trust only records backed by an exact, tenant-owned ledger and outbox entry."""
    event_id = str(event.event_id)
    with session_factory.begin() as db:
        ledger = db.get(CustomerEvent, event_id)
        outbox = db.get(EventOutbox, event_id)
        if ledger is None or outbox is None or ledger.provenance != STREAM_PROVENANCE:
            raise RejectedEvent("unknown_validated_event")
        customer = db.get(Customer, ledger.customer_pk)
        if (customer is None or ledger.tenant_id != event.tenant_id or customer.tenant_id != event.tenant_id
                or customer.customer_id != event.customer_id):
            raise RejectedEvent("invalid_validated_ownership")
        if outbox.payload != event.model_dump(mode="json") or outbox.partition_key.encode() != event.partition_key():
            raise RejectedEvent("validated_outbox_mismatch")
        stream = db.get(CustomerStreamState, customer.id)
        if stream is None:
            raise RuntimeError("Validated event lacks persisted stream state")
        eligible = event.timestamp >= stream.observation_start.replace(tzinfo=UTC)
        stored = db.scalar(insert(ValidatedEventReceipt).values(
            event_id=event_id, eligible=eligible,
        ).on_conflict_do_nothing(index_elements=[ValidatedEventReceipt.event_id]).returning(ValidatedEventReceipt.event_id))
        return Outcome.ACCEPTED if stored is not None else Outcome.DUPLICATE


def _claim(session_factory, debounce: timedelta) -> tuple[str, bool] | None:
    with session_factory.begin() as db:
        # Serialize SQLite writers during selection and linking of pending receipts.
        db.execute(text("BEGIN IMMEDIATE"))
        recovery = db.scalar(select(AnalysisRun.id)
                             .where(AnalysisRun.result["dispatch_pending"].as_boolean().is_(True))
                             .order_by(AnalysisRun.created_at, AnalysisRun.id).limit(1))
        if recovery:
            return recovery, True
        pending = (ValidatedEventReceipt.eligible.is_(True), ValidatedEventReceipt.analysis_run_id.is_(None))
        active = select(AnalysisRun.id).where(
            AnalysisRun.tenant_id == CustomerEvent.tenant_id, AnalysisRun.customer_pk == CustomerEvent.customer_pk,
            AnalysisRun.status.in_(ACTIVE_STATUSES),
        ).correlate(CustomerEvent).exists()
        group = db.execute(
            select(CustomerEvent.tenant_id, CustomerEvent.customer_pk)
            .join_from(ValidatedEventReceipt, CustomerEvent, ValidatedEventReceipt.event_id == CustomerEvent.id)
            .where(*pending, ~active)
            .group_by(CustomerEvent.tenant_id, CustomerEvent.customer_pk)
            .having(func.max(ValidatedEventReceipt.received_at) <= utcnow() - debounce)
            .order_by(func.min(ValidatedEventReceipt.received_at), CustomerEvent.customer_pk).limit(1)
        ).first()
        if group is None:
            return None
        tenant_id, customer_pk = group
        trigger_ids = db.scalars(
            select(ValidatedEventReceipt.event_id).join(CustomerEvent)
            .where(*pending, CustomerEvent.tenant_id == tenant_id, CustomerEvent.customer_pk == customer_pk)
            .order_by(ValidatedEventReceipt.received_at, ValidatedEventReceipt.event_id)
        ).all()
        service = db.get(User, SERVICE_ID)
        if service is None:
            db.add(User(id=SERVICE_ID, email="aura-event-worker@internal.invalid",
                        full_name="AURA event worker", password_hash="!", is_active=False))
            db.flush()
        elif service.is_active or service.password_hash != "!":
            raise RuntimeError("Event worker identity is not disabled for login")
        run_id = str(uuid4())
        db.add(AnalysisRun(
            id=run_id, tenant_id=tenant_id, customer_pk=customer_pk, created_by=SERVICE_ID, status="running",
            result={"origin": "event_driven", "dispatch_pending": True, "trigger_event_ids": trigger_ids},
        ))
        db.flush()
        selected = select(CustomerEvent.id).where(CustomerEvent.tenant_id == tenant_id,
                                                  CustomerEvent.customer_pk == customer_pk)
        db.execute(update(ValidatedEventReceipt).where(*pending, ValidatedEventReceipt.event_id.in_(selected))
                   .values(analysis_run_id=run_id))
        db.add(AuditLog(
            id=str(uuid4()), tenant_id=tenant_id, user_id=SERVICE_ID, action="customer.analysis.event_scheduled",
            resource_type="analysis_run", resource_id=run_id,
            details={"origin": "event_driven", "trigger_count": len(trigger_ids)},
        ))
        return run_id, False


def _payload(session_factory, run_id: str) -> AnalysisStart:
    with session_factory() as db:
        run = db.get(AnalysisRun, run_id)
        customer = db.get(Customer, run.customer_pk)
        tenant = db.get(Tenant, run.tenant_id)
        if customer.tenant_id != tenant.id:
            raise RuntimeError("The scheduled customer is outside the analysis tenant")
        evidence = db.scalars(
            select(CustomerEvent).join(ValidatedEventReceipt)
            .where(ValidatedEventReceipt.analysis_run_id == run_id, CustomerEvent.tenant_id == tenant.id,
                   CustomerEvent.customer_pk == customer.id, CustomerEvent.provenance == STREAM_PROVENANCE)
            .order_by(CustomerEvent.timestamp.desc(), CustomerEvent.id).limit(100)
        ).all()
        events = [
            {"event_id": row.id, "event_type": row.event_type,
             "timestamp": row.timestamp.replace(tzinfo=UTC).isoformat(),
             "payload": row.payload, "indicator": row.payload["feature"], "provenance": row.provenance}
            for row in evidence
        ]
        settings = {**(tenant.settings_json or {}), "llm_enabled": False}
        return AnalysisStart(
            analysis_run_id=run.id, tenant_id=tenant.id, user_id=SERVICE_ID,
            customer_pk=customer.id, customer_id=customer.customer_id, features=customer.features,
            events=events, tenant_settings=settings, mcia_weights=settings.get("mcia_weights"), origin="event_driven",
        )


@dataclass
class DispatchResult:
    created: int = 0
    recovered: int = 0
    pending_approval: int = 0
    completed: int = 0
    failed: int = 0


def dispatch_pending(session_factory, *, limit=20, debounce_seconds=0, should_stop=lambda: False) -> DispatchResult:
    from backend.orchestrator.workflow import dispatch_event_analysis

    result = DispatchResult()
    for _ in range(limit):
        if should_stop():
            break
        claim = _claim(session_factory, timedelta(seconds=debounce_seconds))
        if claim is None:
            break
        run_id, recovered = claim
        if recovered:
            result.recovered += 1
        else:
            result.created += 1
        try:
            dispatch_event_analysis(_payload(session_factory, run_id), session_factory)
        except (SQLAlchemyError, sqlite3.Error, OSError) as exc:
            logger.error("Event analysis left pending run_id=%s error_type=%s", run_id, type(exc).__name__)
            result.failed += 1
            break
        except Exception as exc:
            logger.error("Event analysis failed run_id=%s error_type=%s", run_id, type(exc).__name__)
            with session_factory.begin() as db:
                run = db.get(AnalysisRun, run_id)
                run.status, run.error, run.completed_at = "failed", type(exc).__name__, utcnow()
                run.result = {**run.result, "dispatch_pending": False}
                db.execute(update(Recommendation).where(Recommendation.analysis_run_id == run_id,
                                                       Recommendation.status == "pending_approval")
                           .values(status="analysis_failed"))
            result.failed += 1
            continue
        with session_factory.begin() as db:
            run = db.get(AnalysisRun, run_id)
            run.result = {**run.result, "dispatch_pending": False}
            status = run.status
        logger.info("Event analysis dispatched run_id=%s status=%s recovered=%s", run_id, status, recovered)
        if status == "pending_approval":
            result.pending_approval += 1
        else:
            result.completed += 1
    return result
