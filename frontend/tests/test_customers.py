"""Unit and failure-mode tests for the AURA Customers MVC."""
from unittest.mock import MagicMock

from frontend.controllers.customer_controller import CustomerController
from frontend.services.customer_service import CustomerService
from frontend.utils.exceptions import APIClientError, UnauthorizedError


def test_customer_controller_loads_directory_and_drawer():
    mock_client = MagicMock()
    mock_client.get.side_effect = [
        {
            "total_customers": 12000,
            "analyzed_customers": 5,
            "prediction_risk_distribution": {"CRITICAL": 1, "HIGH": 2, "MEDIUM": 1, "LOW": 1},
            "segment_distribution": [{"segment": "Enterprise", "customers": 4000}],
            "revenue_at_risk": 5000.0,
        },
        {
            "total": 1,
            "items": [{"customer_id": "CUST_00001", "customer_segment": "Enterprise", "churn_probability": 0.78}],
            "limit": 25,
            "offset": 0,
            "sort_by": "churn_probability",
            "descending": True,
        },
        {
            "customer_id": "CUST_00001",
            "customer_segment": "Enterprise",
            "monthly_charges": 1000.0,
            "prediction": {"churn_probability": 0.78, "risk_level": "HIGH"},
        },
        {
            "items": [{"id": "rec-1", "action_name": "Executive Sponsor", "status": "pending_approval", "mcia": {"mcia_score": 0.84}}]
        },
    ]

    controller = CustomerController(CustomerService(mock_client))
    vm = controller.load_customers_view(limit=25, offset=0, sort_by="churn_probability", descending=True)

    assert vm.error_message is None
    assert vm.overview.total_customers == 12000
    assert vm.customers_page.total == 1
    assert vm.selected_detail["customer_id"] == "CUST_00001"
    assert len(vm.selected_recommendations) == 1


def test_customer_controller_handles_401_and_api_down():
    mock_client = MagicMock()
    mock_client.get.side_effect = UnauthorizedError("Token expired", 401)
    controller = CustomerController(CustomerService(mock_client))
    vm = controller.load_customers_view()
    assert vm.unauthorized is True

    mock_client.get.side_effect = APIClientError("API unavailable")
    vm2 = controller.load_customers_view()
    assert vm2.unauthorized is False
    assert "unavailable" in (vm2.error_message or "").lower()


def test_customer_controller_batch_and_single_analysis():
    mock_client = MagicMock()
    mock_client.post.return_value = {"succeeded": 2, "failed": 0, "status": "paused_for_approval"}
    controller = CustomerController(CustomerService(mock_client))

    ok_empty, msg_empty = controller.run_batch_analysis([])
    assert ok_empty is False
    assert "Select at least one" in msg_empty

    ok_batch, msg_batch = controller.run_batch_analysis(["CUST_00001", "CUST_00002"])
    assert ok_batch is True
    assert "2 succeeded" in msg_batch
    mock_client.post.assert_any_call("/api/analysis/batch", json={"customer_ids": ["CUST_00001", "CUST_00002"]}, timeout=60)

    ok_single, _ = controller.run_single_analysis("CUST_00001")
    assert ok_single is True
    mock_client.post.assert_any_call("/api/customers/CUST_00001/analyze", timeout=30)
