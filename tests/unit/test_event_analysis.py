from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from backend.database.models import AnalysisRun, Base, Customer, CustomerEvent, Tenant, ValidatedEventReceipt
from backend.database.session import build_engine
from backend.services.event_analysis import _claim, _payload, queue_validated_event
from backend.services.event_contract import BehaviouralEvent, event_identity
from backend.services.event_ingestion import Outcome, RejectedEvent, persist_event

START = datetime(2026, 11, 1, tzinfo=UTC)


@pytest.fixture
def sessions(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'receipts.sqlite'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    with factory.begin() as db:
        db.add_all([Tenant(id="a", name="A"), Tenant(id="b", name="B")])
        db.flush()
        db.add_all([
            Customer(id="a1", tenant_id="a", customer_id="same", features={"login_frequency_30d": 18}),
            Customer(id="b1", tenant_id="b", customer_id="same", features={"login_frequency_30d": 33}),
        ])
    yield factory
    engine.dispose()


def envelope(sequence=0, day=35, tenant="a"):
    timestamp = START + timedelta(days=day)
    return BehaviouralEvent(
        schema_version="1", event_id=event_identity(tenant, "same", "login", timestamp, sequence),
        tenant_id=tenant, customer_id="same", event_type="login", timestamp=timestamp,
        sequence_id=sequence, source="aura.nhpp", payload={"feature": "login_frequency_30d"},
    )


def test_validated_receipts_group_per_tenant_and_ignore_history(sessions):
    historical, recent, second, other = envelope(day=-1), envelope(), envelope(1), envelope(tenant="b")
    for event in (historical, recent, second, other):
        persist_event(sessions, event, START)
        assert queue_validated_event(sessions, event) == Outcome.ACCEPTED
    assert queue_validated_event(sessions, recent) == Outcome.DUPLICATE
    assert _claim(sessions, timedelta(seconds=60)) is None

    run_id, recovered = _claim(sessions, timedelta(0))
    assert not recovered
    assert _claim(sessions, timedelta(0)) == (run_id, True)
    payload = _payload(sessions, run_id)
    assert payload.tenant_id == "a"
    assert {item["event_id"] for item in payload.events} == {str(recent.event_id), str(second.event_id)}
    assert payload.features["login_frequency_30d"] == 2
    with sessions.begin() as db:
        run = db.get(AnalysisRun, run_id)
        assert not db.get(ValidatedEventReceipt, str(historical.event_id)).eligible
        run.status = "pending_approval"
        run.result = {**run.result, "dispatch_pending": False}

    other_id, _ = _claim(sessions, timedelta(0))
    assert _payload(sessions, other_id).tenant_id == "b"


def test_validated_queue_requires_exact_tenant_owned_evidence(sessions):
    event = envelope()
    with pytest.raises(RejectedEvent, match="unknown_validated_event"):
        queue_validated_event(sessions, event)
    persist_event(sessions, event, START)
    with sessions.begin() as db:
        db.get(CustomerEvent, str(event.event_id)).customer_pk = "b1"
    with pytest.raises(RejectedEvent, match="invalid_validated_ownership"):
        queue_validated_event(sessions, event)
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(ValidatedEventReceipt)) == 0
