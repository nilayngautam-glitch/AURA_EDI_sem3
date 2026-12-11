"""Unit tests for AURA Causal Explorer & NetworkX Graph MVC layers."""
from datetime import datetime, timedelta, timezone
import importlib
import json
from unittest.mock import MagicMock

from frontend.controllers.causal_controller import CausalController
from frontend.services.causal_service import CausalService
from frontend.utils.exceptions import APIClientError, ForbiddenError, UnauthorizedError


def _make_mock_client():
    client = MagicMock()
    now = datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc)
    recent_1 = (now - timedelta(days=2)).isoformat()
    recent_2 = (now - timedelta(days=3)).isoformat()
    older = (now - timedelta(days=20)).isoformat()

    def fake_get(path, params=None, timeout=12):
        if path == "/api/health":
            return {"status": "ok"}
        if path == "/api/dashboard/overview":
            return {"pending_recommendations": 2}
        if path == "/api/customers":
            return {
                "total": 2,
                "items": [
                    {
                        "customer_id": "CUST_00001",
                        "segment": "Enterprise",
                        "churn_probability": 0.82,
                        "risk_level": "CRITICAL",
                    },
                    {
                        "customer_id": "CUST_00002",
                        "segment": "SMB",
                        "churn_probability": 0.14,
                        "risk_level": "LOW",
                    },
                ],
            }
        if path == "/api/customers/CUST_00001":
            return {
                "customer_id": "CUST_00001",
                "segment": "Enterprise",
                "features": {
                    "support_tickets_30d": 5,
                    "payment_failures_90d": 2,
                },
                "prediction": {
                    "churn_probability": 0.82,
                    "risk_level": "CRITICAL",
                },
            }
        if path == "/api/customers/CUST_00001/graph":
            return {
                "nodes": [
                    {"id": "CUST_00001", "kind": "customer", "provenance": "source customer record"},
                    {"id": "SIM-1", "kind": "event", "event_type": "support_ticket", "timestamp": recent_1, "provenance": "simulated"},
                    {"id": "SIM-2", "kind": "event", "event_type": "support_ticket", "timestamp": recent_2, "provenance": "simulated"},
                    {"id": "SIM-3", "kind": "event", "event_type": "payment_failure", "timestamp": older, "provenance": "simulated"},
                    {"id": "indicator:support_tickets_30d", "kind": "indicator", "provenance": "derived from aggregate feature"},
                    {"id": "indicator:payment_failures_90d", "kind": "indicator", "provenance": "derived from aggregate feature"},
                ],
                "edges": [
                    {"source": "CUST_00001", "target": "SIM-1", "relation": "has_event"},
                    {"source": "CUST_00001", "target": "SIM-2", "relation": "has_event"},
                    {"source": "CUST_00001", "target": "SIM-3", "relation": "has_event"},
                    {"source": "SIM-1", "target": "indicator:support_tickets_30d", "relation": "illustrates"},
                    {"source": "SIM-2", "target": "indicator:support_tickets_30d", "relation": "illustrates"},
                    {"source": "SIM-3", "target": "indicator:payment_failures_90d", "relation": "illustrates"},
                ],
                "provenance": "Customer aggregate fields are source data; timestamped events are simulated.",
            }
        if path == "/api/customers/CUST_00001/events":
            return {
                "count": 3,
                "provenance": "simulated from aggregate features",
                "items": [
                    {"event_id": "SIM-3", "customer_id": "CUST_00001", "event_type": "payment_failure", "timestamp": older, "indicator": "payment_failures_90d", "severity": "high"},
                    {"event_id": "SIM-2", "customer_id": "CUST_00001", "event_type": "support_ticket", "timestamp": recent_2, "indicator": "support_tickets_30d", "severity": "medium"},
                    {"event_id": "SIM-1", "customer_id": "CUST_00001", "event_type": "support_ticket", "timestamp": recent_1, "indicator": "support_tickets_30d", "severity": "medium"},
                ],
            }
        if path == "/api/actions":
            return [
                {"id": "priority_support", "name": "Priority technical support", "mcia_score": 0.45, "approval_required": True}
            ]
        return {}

    client.get.side_effect = fake_get
    client.post.return_value = {"run_id": "run-abc-1234", "status": "pending_approval", "recommendations": [{"id": "rec-1"}]}
    return client


def test_load_causal_view_and_networkx_metrics():
    controller = CausalController(CausalService(_make_mock_client()))
    vm = controller.load_causal_view()

    assert vm.health_ok is True
    assert vm.selected_customer_id == "CUST_00001"
    assert vm.error_message is None
    assert len(vm.events) == 3
    assert len(vm.actions) == 1

    graph, summary, metrics = controller.build_filtered_graph(
        vm.raw_graph,
        customer_detail=vm.customer_detail,
    )
    assert summary.node_count == 6
    assert summary.edge_count == 6
    assert summary.event_count == 3
    assert summary.indicator_count == 2
    assert summary.has_edge_weights is False
    assert summary.top_indicator_node == "indicator:support_tickets_30d"
    assert metrics["indicator:support_tickets_30d"].feature_value == 5
    assert metrics["indicator:support_tickets_30d"].degree == 2
    assert metrics["CUST_00001"].degree == 3
    assert graph.number_of_nodes() == 6


def test_causal_filters_layouts_and_exports():
    controller = CausalController(CausalService(_make_mock_client()))
    vm = controller.load_causal_view()

    # 7-day horizon excludes the 20-day-old event SIM-3
    g_7d, sum_7d, _ = controller.build_filtered_graph(
        vm.raw_graph,
        customer_detail=vm.customer_detail,
        horizon="Last 7 Days",
    )
    assert sum_7d.event_count == 2
    assert "SIM-3" not in g_7d

    # Relation filter: has_event keeps customer + events only
    g_rel, sum_rel, _ = controller.build_filtered_graph(
        vm.raw_graph,
        customer_detail=vm.customer_detail,
        relation_filter="has_event (Customer → Events)",
    )
    assert sum_rel.indicator_count == 0
    assert sum_rel.edge_count == 3

    # Layouts
    for eng in ("Force-Directed Spring 2D", "Radial Tree", "Hierarchical DAG"):
        pos = controller.compute_layout(g_7d, eng)
        assert set(pos.keys()) == set(g_7d.nodes())

    # GraphML & JSON exports
    graphml = controller.export_graphml(g_7d)
    assert "<graphml" in graphml
    assert "CUST_00001" in graphml

    parsed_json = json.loads(controller.export_graph_json(g_7d, sum_7d))
    assert parsed_json["summary"]["event_count"] == 2
    assert len(parsed_json["nodes"]) == sum_7d.node_count

    # Plotly figure builder
    page_mod = importlib.import_module("frontend.pages.04_Causal_Explorer")
    fig = page_mod._build_plotly_graph(g_7d, controller.compute_layout(g_7d, "Radial Tree"), {}, "CUST_00001", zoom_level=1.25, drag_mode="zoom")
    assert fig is not None
    assert fig.layout.dragmode == "zoom"


def test_trigger_strategy_workflow_and_error_handling():
    client = _make_mock_client()
    controller = CausalController(CausalService(client))

    ok, msg, res = controller.trigger_five_agent_analysis("CUST_00001")
    assert ok is True
    assert "pending_approval" in msg
    assert res is not None
    client.post.assert_called_once_with("/api/customers/CUST_00001/analyze", timeout=30)

    client.post.side_effect = ForbiddenError("Forbidden", status_code=403)
    ok_forb, msg_forb, _ = controller.trigger_five_agent_analysis("CUST_00001")
    assert ok_forb is False
    assert "Permission denied" in msg_forb


def test_load_causal_handles_401_and_api_errors():
    c1 = MagicMock()
    c1.get.side_effect = [
        {"status": "ok"},
        {"pending_recommendations": 0},
        UnauthorizedError("Expired", status_code=401),
    ]
    vm1 = CausalController(CausalService(c1)).load_causal_view()
    assert vm1.unauthorized is True

    c2 = MagicMock()
    c2.get.side_effect = [
        {"status": "ok"},
        {"pending_recommendations": 0},
        APIClientError("API offline", status_code=503),
    ]
    vm2 = CausalController(CausalService(c2)).load_causal_view()
    assert vm2.unauthorized is False
    assert "API offline" in (vm2.error_message or "")
