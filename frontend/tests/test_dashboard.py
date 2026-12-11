"""Unit, boundary, and failure-mode tests for the AURA Dashboard MVC."""
from unittest.mock import MagicMock
import pytest

from frontend.config.settings import classify_risk
from frontend.controllers.dashboard_controller import DashboardController
from frontend.services.dashboard_service import DashboardService
from frontend.utils.exceptions import APIClientError, DataConsistencyError, UnauthorizedError
from frontend.utils.validators import validate_risk_distribution_sum


@pytest.mark.parametrize(
    "probability,expected_label",
    [
        (0.1999, "Low"),
        (0.20, "Medium"),
        (0.3799, "Medium"),
        (0.38, "High"),
        (0.6999, "High"),
        (0.70, "Critical"),
    ],
)
def test_risk_classification_boundaries(probability: float, expected_label: str):
    assert classify_risk(probability).label == expected_label


def test_risk_distribution_consistency_passes():
    validate_risk_distribution_sum({"CRITICAL": 2, "HIGH": 3, "MEDIUM": 5, "LOW": 10}, 20)


def test_risk_distribution_consistency_fails_on_mismatch():
    with pytest.raises(DataConsistencyError):
        validate_risk_distribution_sum({"CRITICAL": 2, "HIGH": 3, "MEDIUM": 5, "LOW": 9}, 20)


def test_dashboard_controller_loads_real_backend_payload():
    mock_client = MagicMock()
    mock_client.get.side_effect = [
        {
            "total_customers": 12000,
            "analyzed_customers": 10,
            "prediction_risk_distribution": {"CRITICAL": 2, "HIGH": 3, "MEDIUM": 2, "LOW": 3},
            "pending_recommendations": 4,
            "approved_interventions": 1,
            "dataset_label_summary": {"rows": 12000},
        },
        {"status": "ok", "model_available": True},
        {"agents": [{"name": "Detect", "mode": "deterministic", "available": True}], "llm_gateway": {"available": False}},
        {"total": 1, "items": [{"customer_id": "CUST_00001", "churn_probability": 0.78, "risk_level": "CRITICAL"}]},
        {"total": 1, "items": [{"id": "rec-1", "customer_id": "CUST_00001", "action_name": "Billing Support", "status": "pending_approval"}]},
        {"total": 1, "items": [{"id": "aud-1", "action": "analysis.completed", "created_at": "2026-12-05T10:00:00Z"}]},
    ]
    controller = DashboardController(DashboardService(mock_client))
    vm = controller.load_dashboard()

    assert vm.error_message is None
    assert vm.consistency_warning is None
    assert vm.overview.total_customers == 12000
    assert vm.health.status == "ok"
    assert len(vm.customers) == 1
    assert len(vm.recommendations) == 1
    assert len(vm.recent_audit) == 1


def test_dashboard_controller_handles_unauthorized():
    mock_client = MagicMock()
    mock_client.get.side_effect = UnauthorizedError("Session expired", 401)
    controller = DashboardController(DashboardService(mock_client))
    vm = controller.load_dashboard()

    assert vm.unauthorized is True
    assert "Session expired" in (vm.error_message or "")


def test_dashboard_controller_handles_api_unavailable():
    mock_client = MagicMock()
    mock_client.get.side_effect = APIClientError("AURA API is unavailable")
    controller = DashboardController(DashboardService(mock_client))
    vm = controller.load_dashboard()

    assert vm.unauthorized is False
    assert "unavailable" in (vm.error_message or "").lower()


def test_dashboard_controller_mcia_approve_and_reject():
    mock_client = MagicMock()
    mock_client.post.return_value = {"message": "Execution is simulated; customer retention outcome remains unknown."}
    controller = DashboardController(DashboardService(mock_client))

    ok, msg = controller.approve_recommendation("rec-1", "Approved")
    assert ok is True
    assert "simulated" in msg.lower()
    mock_client.post.assert_called_with(
        "/api/recommendations/rec-1/approve",
        json={"note": "Approved"},
        timeout=20,
    )

    ok_rej, _ = controller.reject_recommendation("rec-1", "Rejected")
    assert ok_rej is True
    mock_client.post.assert_called_with(
        "/api/recommendations/rec-1/reject",
        json={"note": "Rejected"},
        timeout=20,
    )
