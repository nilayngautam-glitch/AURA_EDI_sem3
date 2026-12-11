"""Dashboard service communicating with existing AURA FastAPI endpoints."""
from frontend.models.dashboard_models import (
    AgentsStatusResponse,
    AuditActivityItem,
    DashboardOverview,
    HealthStatus,
)
from frontend.services.api_client import APIClient


class DashboardService:
    def __init__(self, client: APIClient):
        self.client = client

    def get_overview(self) -> DashboardOverview:
        payload = self.client.get("/api/dashboard/overview")
        return DashboardOverview.model_validate(payload or {})

    def get_health(self) -> HealthStatus:
        payload = self.client.get("/api/health")
        return HealthStatus.model_validate(payload or {})

    def get_agents_status(self) -> AgentsStatusResponse:
        payload = self.client.get("/api/agents/status")
        return AgentsStatusResponse.model_validate(payload or {})

    def get_customers(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
        risk_level: str | None = None,
        sort_by: str = "churn_probability",
        descending: bool = True,
    ) -> dict:
        params: dict = {
            "limit": limit,
            "offset": offset,
            "sort_by": sort_by,
            "descending": descending,
        }
        if search:
            params["search"] = search
        if risk_level and risk_level.lower() != "all":
            params["risk_level"] = risk_level.upper()
        return self.client.get("/api/customers", params=params) or {"total": 0, "items": []}

    def get_recommendations(
        self,
        *,
        limit: int = 50,
        status: str | None = None,
        customer_id: str | None = None,
    ) -> dict:
        params: dict = {"limit": limit}
        if status:
            params["status"] = status
        if customer_id:
            params["customer_id"] = customer_id
        return self.client.get("/api/recommendations", params=params) or {"total": 0, "items": []}

    def get_recent_audit(self, *, limit: int = 8) -> list[AuditActivityItem]:
        payload = self.client.get("/api/audit", params={"limit": limit, "offset": 0}) or {}
        items = payload.get("items", [])
        return [AuditActivityItem.model_validate(item) for item in items]

    def get_customer_detail(self, customer_id: str) -> dict:
        return self.client.get(f"/api/customers/{customer_id}") or {}

    def get_customer_graph(self, customer_id: str) -> dict:
        return self.client.get(f"/api/customers/{customer_id}/graph") or {}

    def approve_recommendation(self, recommendation_id: str, note: str = "Approved from Command Center") -> dict:
        return self.client.post(
            f"/api/recommendations/{recommendation_id}/approve",
            json={"note": note},
            timeout=20,
        ) or {}

    def reject_recommendation(self, recommendation_id: str, note: str = "Rejected from Command Center") -> dict:
        return self.client.post(
            f"/api/recommendations/{recommendation_id}/reject",
            json={"note": note},
            timeout=20,
        ) or {}

    def scan_network_batch(self, limit: int = 10) -> dict:
        unanalyzed = self.get_customers(limit=limit, risk_level="NOT_ANALYZED", sort_by="customer_id", descending=False)
        customer_ids = [item["customer_id"] for item in unanalyzed.get("items", []) if item.get("customer_id")]
        if not customer_ids:
            fallback = self.get_customers(limit=limit, sort_by="customer_id", descending=False)
            customer_ids = [item["customer_id"] for item in fallback.get("items", []) if item.get("customer_id")]
        if not customer_ids:
            return {"succeeded": 0, "failed": 0, "results": []}
        return self.client.post(
            "/api/analysis/batch",
            json={"customer_ids": customer_ids},
            timeout=45,
        ) or {}

    def logout(self) -> None:
        self.client.post("/api/auth/logout", timeout=5)
