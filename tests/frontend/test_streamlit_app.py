from streamlit.testing.v1 import AppTest
from datetime import UTC, datetime, timedelta
from pathlib import Path
import json
from uuid import uuid4
from types import SimpleNamespace
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend.main import app as fastapi_app
from backend.database.models import Base, Customer, EventOutbox, Recommendation, utcnow
from backend.database.session import get_db
from backend.services.event_analysis import dispatch_pending, queue_validated_event
from backend.services.event_contract import BehaviouralEvent, event_identity
from backend.services.event_ingestion import persist_event
from ml.inference.predict import ROOT


def test_streamlit_login_view_renders_without_backend():
    app=AppTest.from_file(Path(__file__).resolve().parents[2]/"frontend"/"app.py").run(timeout=10)
    assert not app.exception
    assert any(element.value == "AURA" for element in app.title)
    assert any(element.label == "Account" for element in app.radio)


def test_authenticated_dashboard_and_customer_search_render_with_live_api(client, monkeypatch):
    import frontend.api as frontend_api
    owner=client.test_client.post("/api/auth/signup",json={"email":"ui@example.test","password":"correct horse battery",
        "full_name":"UI Tester","organization_name":"UI Workspace"}).json()
    row=pd.read_csv(ROOT/"data/raw/AURA_Synthetic_Customer_Retention_Dataset.csv").iloc[0]
    features=json.loads(row.drop(labels=["customer_id","churn"]).to_json())
    with client.factory() as db:
        db.add(Customer(id=str(uuid4()),tenant_id=owner["tenant"]["id"],customer_id=str(row.customer_id),
            segment=str(features["customer_segment"]),features=features)); db.commit()
    def bridge(method,url,**kwargs):
        kwargs.pop("timeout",None)
        response=client.test_client.request(method,url.replace("http://127.0.0.1:8000",""),**kwargs)
        response.ok=response.is_success
        return response
    monkeypatch.setattr(frontend_api.requests,"request",bridge)
    path=Path(__file__).resolve().parents[2]/"frontend"/"app.py"
    app_test=AppTest.from_file(path)
    app_test.session_state["access_token"]=owner["access_token"]
    app_test.run(timeout=15)
    assert not app_test.exception
    assert any("Total customers" in element.label for element in app_test.metric)
    app_test.session_state["active_page"]="Customers"
    app_test.run(timeout=15)
    assert not app_test.exception
    assert any(str(row.customer_id) in str(item.value) for item in app_test.dataframe)
    open_profile=next(button for button in app_test.button if button.label=="Open customer profile")
    open_profile.click().run(timeout=15)
    assert not app_test.exception
    assert any(element.value=="Customer profile" for element in app_test.title)
    run_button=next(button for button in app_test.button if button.label=="Run five-agent analysis")
    run_button.click().run(timeout=20)
    assert not app_test.exception
    assert any("Workflow status" in str(markdown.value) for markdown in app_test.markdown)
    app_test.session_state["active_page"]="Retention center"
    app_test.run(timeout=15)
    assert not app_test.exception
    review=next(box for box in app_test.checkbox if box.label=="I reviewed this simulated recommendation")
    approve=next(button for button in app_test.button if button.label=="Approve and simulate")
    assert not approve.disabled, "Form buttons must remain submit-capable; confirmation is enforced after submit."
    approve.click().run(timeout=15)
    assert any("Confirm that you reviewed" in str(item.value) for item in app_test.warning)
    assert not app_test.exception
    review=next(box for box in app_test.checkbox if box.label=="I reviewed this simulated recommendation")
    review.check().run(timeout=15)
    approve=next(button for button in app_test.button if button.label=="Approve and simulate")
    approve.click().run(timeout=20)
    assert not app_test.exception
    for page in ("Overview","Customers","Customer profile","Model report","Causal explorer",
                 "Retention center","History & activity","Datasets","Reports","Settings"):
        app_test.session_state["active_page"]=page
        app_test.run(timeout=20)
        assert not app_test.exception, f"Streamlit page failed: {page}; {app_test.exception}"


@pytest.fixture
def client():
    engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
    @event.listens_for(engine,"connect")
    def fk(connection,_record):
        cursor=connection.cursor(); cursor.execute("PRAGMA foreign_keys=ON"); cursor.close()
    Base.metadata.create_all(engine)
    factory=sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
    def override_db():
        session=factory()
        try: yield session
        finally: session.close()
    fastapi_app.dependency_overrides[get_db]=override_db
    with TestClient(fastapi_app) as test_client:
        yield SimpleNamespace(factory=factory,test_client=test_client)
    fastapi_app.dependency_overrides.clear(); Base.metadata.drop_all(engine); engine.dispose()


@pytest.fixture
def stream_workspace(client):
    def signup(label):
        response = client.test_client.post("/api/auth/signup", json={
            "email": f"{label}@example.test", "password": "correct horse battery",
            "full_name": label, "organization_name": f"{label} workspace",
        })
        assert response.status_code == 201
        return response.json()

    owner, other = signup("pipeline"), signup("outside")
    tenant = owner["tenant"]["id"]
    row = pd.read_csv(ROOT / "data/raw/AURA_Synthetic_Test.csv").set_index("customer_id").loc["CUST_04562"]
    features = json.loads(row.drop("churn").to_json())
    customer_id = "CUST_04562"
    with client.factory.begin() as db:
        db.add(Customer(id=str(uuid4()), tenant_id=tenant, customer_id=customer_id, features=features))
    beginning = datetime(2026, 11, 1, tzinfo=UTC)
    observed = beginning + timedelta(days=35)
    envelope = BehaviouralEvent(
        schema_version="1", tenant_id=tenant, customer_id=customer_id, timestamp=observed,
        event_id=event_identity(tenant, customer_id, "payment_failure", observed, 0),
        event_type="payment_failure", source="aura.nhpp", sequence_id=0,
        payload={"feature": "payment_failures_90d"},
    )
    persist_event(client.factory, envelope, beginning)
    with client.factory.begin() as db:
        db.get(EventOutbox, str(envelope.event_id)).published_at = utcnow()
    queue_validated_event(client.factory, envelope)
    return SimpleNamespace(owner=owner, other=other, customer=customer_id, envelope=envelope)


def _headers(account):
    return {"Authorization": f"Bearer {account['access_token']}"}


def test_event_visibility_endpoints_are_tenant_scoped(client, stream_workspace, monkeypatch):
    monkeypatch.setattr("backend.main.broker_connectivity", lambda: "unreachable")
    api, workspace = client.test_client, stream_workspace
    owner, outsider = _headers(workspace.owner), _headers(workspace.other)
    dashboard = api.get("/api/dashboard/events", headers=owner).json()
    assert dashboard["broker"] == "unreachable"
    assert dashboard["accepted_events"] == dashboard["affected_customers"] == dashboard["validated_receipts"] == 1
    assert dashboard["events_by_type"] == {"payment_failure": 1}
    assert dashboard["outbox_pending"] == 0 and dashboard["outbox_published"] == 1
    assert dashboard["customers_waiting_for_analysis"] == 1
    assert dashboard["last_seen"]["relay"]
    assert api.get("/api/dashboard/events", headers=outsider).json()["accepted_events"] == 0
    assert api.get("/api/dashboard/events").status_code == 401
    path = f"/api/customers/{workspace.customer}"
    assert api.get(f"{path}/events", params={"source": "kafka"}, headers=outsider).status_code == 404
    stream = api.get(f"{path}/events", params={"source": "kafka"}, headers=owner).json()
    assert stream["items"][0]["event_id"] == str(workspace.envelope.event_id)
    assert stream["items"][0]["payload"] == {"feature": "payment_failures_90d"}
    assert stream["feature_sources"]["login_frequency_30d"] == "stream_window"
    assert stream["feature_sources"]["payment_failures_90d"] == "imported_baseline"
    graph = api.get(f"{path}/graph", params={"source": "kafka"}, headers=owner).json()
    assert any(node["id"] == str(workspace.envelope.event_id) and "Kafka ledger" in node["provenance"] for node in graph["nodes"])
    assert api.get(f"{path}/predictions", headers=owner).json() == {"items": []}
    assert api.get(f"{path}/predictions", headers=outsider).status_code == 404
    assert dispatch_pending(client.factory).pending_approval == 1
    listing = api.get("/api/analysis", params={"origin": "event_driven", "customer_id": workspace.customer}, headers=owner).json()
    assert listing["total"] == 1 and listing["items"][0]["origin"] == "event_driven"
    run = api.get(f"/api/analysis/{listing['items'][0]['run_id']}", headers=owner).json()
    assert run["result"]["trigger_event_ids"] == [str(workspace.envelope.event_id)]
    assert run["status"] == "pending_approval" and run["reviews"] == []
    assert api.get(f"{path}/predictions", headers=owner).json()["items"][0]["model_version"] == "churn-v1"


def test_streamlit_pipeline_profile_and_scores(client, stream_workspace, monkeypatch):
    import frontend.api as frontend_api

    monkeypatch.setattr("backend.main.broker_connectivity", lambda: "unreachable")
    api, workspace = client.test_client, stream_workspace
    headers = _headers(workspace.owner)
    assert dispatch_pending(client.factory).pending_approval == 1
    recommendations = api.get("/api/recommendations", headers=headers).json()["items"]
    first = recommendations[0]
    with client.factory.begin() as db:
        row = db.get(Recommendation, first["id"])
        row.mcia = {key: value for key, value in row.mcia.items() if key != "breakdown"}

    def bridge(method, url, **kwargs):
        kwargs.pop("timeout", None)
        response = api.request(method, url.replace("http://127.0.0.1:8000", ""), **kwargs)
        response.ok = response.is_success
        return response

    monkeypatch.setattr(frontend_api.requests, "request", bridge)
    app_test = AppTest.from_file(ROOT / "frontend/app.py")
    app_test.session_state["access_token"] = workspace.owner["access_token"]
    app_test.session_state["selected_customer_id"] = workspace.customer
    app_test.run(timeout=20)
    assert not app_test.exception
    assert any(metric.label == "Accepted streaming events" and metric.value == "1" for metric in app_test.metric)
    assert any("Kafka broker" in item.value and "Unreachable" in item.value for item in app_test.markdown)
    empty = AppTest.from_file(ROOT / "frontend/app.py")
    empty.session_state["access_token"] = workspace.other["access_token"]
    empty.run(timeout=20)
    assert not empty.exception
    assert any("No streaming events recorded" in item.value for item in empty.info)
    app_test.session_state["active_page"] = "Customer profile"
    app_test.run(timeout=20)
    assert not app_test.exception
    assert any("Event-triggered" in item.value for item in app_test.caption)
    assert any(str(workspace.envelope.event_id) in str(item.value) for item in app_test.dataframe)
    assert any(button.label == "Run five-agent analysis" for button in app_test.button)
    app_test.session_state["active_page"] = "Retention center"
    app_test.run(timeout=20)
    assert not app_test.exception
    assert any("Weighted contribution" in item.value.columns for item in app_test.dataframe)
    assert any("criterion breakdown was not recorded" in item.value for item in app_test.caption)
    app_test.session_state["active_page"] = "Causal explorer"
    app_test.run(timeout=20)
    next(button for button in app_test.button if button.label == "Load descriptive graph").click().run(timeout=20)
    assert not app_test.exception
    assert any(str(workspace.envelope.event_id) in str(item.value) for item in app_test.dataframe)
    app_test.session_state["active_page"] = "History & activity"
    app_test.run(timeout=20)
    next(control for control in app_test.selectbox if control.label == "Analysis origin").set_value("event_driven").run(timeout=20)
    assert not app_test.exception
    assert any("Event-triggered" in str(item.value) for item in app_test.dataframe)

    def unavailable(method, url, **kwargs):
        if url.endswith("/api/dashboard/events"):
            raise frontend_api.requests.ConnectionError("verification probe")
        return bridge(method, url, **kwargs)

    monkeypatch.setattr(frontend_api.requests, "request", unavailable)
    app_test.session_state["active_page"] = "Overview"
    app_test.run(timeout=20)
    assert not app_test.exception
    assert any("Event metrics are unavailable" in item.value for item in app_test.warning)
