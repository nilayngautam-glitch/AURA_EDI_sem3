"""Unit tests for AURA Churn History & Retention Activity Ledger MVC layers."""
from datetime import datetime, timedelta, timezone
import importlib
import json
from unittest.mock import MagicMock

from frontend.controllers.churn_controller import ChurnController
from frontend.models.churn_models import OutcomeCreateRequest
from frontend.services.churn_service import ChurnService
from frontend.utils.exceptions import APIClientError, ForbiddenError, UnauthorizedError


def _make_mock_client():
    client = MagicMock()
    now = datetime.now(timezone.utc)
    recent_iso = (now - timedelta(hours=2)).isoformat()
    old_iso = (now - timedelta(days=45)).isoformat()

    def fake_get(path, params=None, timeout=12):
        if path == "/api/health":
            return {"status": "ok", "model_available": True, "database": {"dialect": "sqlite", "connected": True}}
        if path == "/api/reports/overview":
            return {
                "customers": 12000,
                "analysis_runs": 2,
                "recommendations": 2,
                "simulated_executions": 1,
                "recorded_outcomes": {"retained": 1, "churned": 0},
                "recommendation_status_distribution": {"executed": 1, "rejected": 1},
                "retention_claim": "No retention or ROI inference is made from execution counts.",
            }
        if path == "/api/audit":
            return {
                "total": 2,
                "items": [
                    {
                        "id": "aud-1",
                        "action": "recommendation.approved",
                        "resource_type": "recommendation",
                        "resource_id": "rec-1",
                        "details": {"analysis_run_id": "run-1"},
                        "created_at": recent_iso,
                    },
                    {
                        "id": "aud-2",
                        "action": "recommendation.rejected",
                        "resource_type": "recommendation",
                        "resource_id": "rec-2",
                        "details": {"analysis_run_id": "run-2"},
                        "created_at": old_iso,
                    },
                ],
            }
        if path == "/api/analysis":
            return {
                "total": 1,
                "items": [
                    {
                        "run_id": "run-1",
                        "customer_id": "CUST_00001",
                        "status": "completed",
                        "created_at": recent_iso,
                        "completed_at": recent_iso,
                    }
                ],
            }
        if path == "/api/recommendations":
            return {
                "total": 2,
                "items": [
                    {
                        "id": "rec-1",
                        "customer_id": "CUST_00001",
                        "risk_level": "HIGH",
                        "churn_probability": 0.55,
                        "analysis_run_id": "run-1",
                        "action_id": "ACT-01",
                        "action_name": "Priority support",
                        "rationale": "Elevated support friction.",
                        "mcia": {"mcia_score": 0.81},
                        "eligibility": "eligible",
                        "status": "executed",
                        "created_at": recent_iso,
                    },
                    {
                        "id": "rec-2",
                        "customer_id": "CUST_00002",
                        "risk_level": "MEDIUM",
                        "churn_probability": 0.25,
                        "analysis_run_id": "run-2",
                        "action_id": "ACT-02",
                        "action_name": "Discount offer",
                        "rationale": "Margin check.",
                        "mcia": {"mcia_score": 0.41},
                        "eligibility": "eligible",
                        "status": "rejected",
                        "created_at": old_iso,
                    },
                ],
            }
        if path == "/api/interventions":
            return {
                "total": 1,
                "items": [
                    {
                        "execution_id": "exec-1",
                        "recommendation_id": "rec-1",
                        "customer_id": "CUST_00001",
                        "action_name": "Priority support",
                        "status": "simulated",
                        "simulated": True,
                        "result": {"channel": "email"},
                        "executed_at": recent_iso,
                        "outcomes": [
                            {
                                "status": "retained",
                                "feedback_at": recent_iso,
                                "notes": "Customer renewed.",
                            }
                        ],
                    }
                ],
            }
        if path == "/api/analysis/run-1":
            return {
                "run_id": "run-1",
                "customer_id": "CUST_00001",
                "status": "completed",
                "agent_executions": [
                    {"agent": "Detect", "status": "completed", "error": None},
                    {"agent": "Predict", "status": "completed", "error": None},
                ],
            }
        if path == "/api/recommendations/rec-1":
            return {
                "id": "rec-1",
                "approval": {"decision": "approved", "reviewer_id": "usr-admin-1", "reason": "Approved"},
            }
        return {}

    client.get.side_effect = fake_get
    client.post.return_value = {
        "outcome_id": "out-new-1234",
        "outcome_status": "retained",
        "recorded_at": recent_iso,
        "note": "This is manually recorded follow-up, not a model-verified causal intervention effect.",
    }
    return client


def test_load_history_view_builds_real_entries_without_fabricated_hashes():
    controller = ChurnController(ChurnService(_make_mock_client()))
    vm = controller.load_history_view()

    assert vm.health_ok is True
    assert vm.error_message is None
    assert vm.overview is not None
    assert vm.overview.simulated_executions == 1
    assert vm.audit_page.total == 2
    assert len(vm.entries) == 7  # 1 execution + 1 outcome + 2 recs + 1 run + 2 audits

    # Neither actor nor SHA-256 hash is invented on list entries
    for entry in vm.entries:
        assert entry.event_hash is None
        assert entry.actor is None


def test_filter_entries_by_category_outcome_horizon_and_search():
    controller = ChurnController(ChurnService(_make_mock_client()))
    vm = controller.load_history_view()

    only_rejections = controller.filter_entries(vm.entries, category="Rejection")
    assert len(only_rejections) == 2
    assert all(e.category == "Rejection" for e in only_rejections)

    only_recent_7d = controller.filter_entries(vm.entries, horizon="7D")
    assert len(only_recent_7d) == 5

    only_cust2 = controller.filter_entries(vm.entries, search="CUST_00002")
    assert len(only_cust2) == 1
    assert only_cust2[0].customer_id == "CUST_00002"

    only_retained = controller.filter_entries(vm.entries, outcome_filter="Retained")
    assert len(only_retained) == 1
    assert only_retained[0].source_type == "outcome"


def test_record_outcome_posts_to_real_endpoint_and_handles_errors():
    client = _make_mock_client()
    controller = ChurnController(ChurnService(client))

    ok, msg = controller.record_outcome(
        intervention_id="exec-1",
        outcome_status="retained",
        customer_response="Renewed annual plan",
        notes="Verified with CSM",
    )
    assert ok is True
    assert "retained" in msg
    client.post.assert_called_once()
    call_args = client.post.call_args
    assert call_args.args[0] == "/api/interventions/exec-1/outcome"
    assert call_args.kwargs["json"]["outcome_status"] == "retained"

    # Forbidden handling
    client.post.side_effect = ForbiddenError("Not authorized", status_code=403)
    ok_forb, msg_forb = controller.record_outcome(intervention_id="exec-1", outcome_status="churned")
    assert ok_forb is False
    assert "Permission denied" in msg_forb


def test_load_history_handles_unauthorized_and_api_errors():
    client = MagicMock()
    client.get.side_effect = UnauthorizedError("Token expired", status_code=401)
    controller = ChurnController(ChurnService(client))
    vm = controller.load_history_view()
    assert vm.unauthorized is True
    assert "Token expired" in (vm.error_message or "")

    client2 = MagicMock()
    client2.get.side_effect = [
        {"status": "ok"},
        APIClientError("Backend timeout", status_code=504),
    ]
    vm2 = ChurnController(ChurnService(client2)).load_history_view()
    assert vm2.unauthorized is False
    assert "Backend timeout" in (vm2.error_message or "")


def test_export_csv_and_json_serializers():
    page_mod = importlib.import_module("frontend.pages.03_Churn_History")
    controller = ChurnController(ChurnService(_make_mock_client()))
    vm = controller.load_history_view()

    csv_text = page_mod._entries_to_csv(vm.entries)
    assert "entry_id,source_type,category" in csv_text
    assert "CUST_00001" in csv_text

    parsed = json.loads(page_mod._entries_to_json(vm.entries))
    assert isinstance(parsed, list)
    assert len(parsed) == len(vm.entries)
    assert OutcomeCreateRequest(outcome_status="unknown").outcome_status == "unknown"
