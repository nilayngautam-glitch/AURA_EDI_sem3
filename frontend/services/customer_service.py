"""Customer service communicating with real AURA FastAPI endpoints."""
from frontend.models.customer_models import CustomerListResponse
from frontend.models.dashboard_models import DashboardOverview
from frontend.services.api_client import APIClient


class CustomerService:
    def __init__(self, client: APIClient):
        self.client = client

    def get_overview(self) -> DashboardOverview:
        payload = self.client.get("/api/dashboard/overview")
        return DashboardOverview.model_validate(payload or {})

    def list_customers(
        self,
        *,
        limit: int = 25,
        offset: int = 0,
        search: str | None = None,
        risk_level: str | None = None,
        segment: str | None = None,
        sort_by: str = "customer_id",
        descending: bool = False,
    ) -> CustomerListResponse:
        params: dict = {
            "limit": limit,
            "offset": offset,
            "sort_by": sort_by,
            "descending": descending,
        }
        if search:
            params["search"] = search
        if risk_level and risk_level.lower() not in ("all", "all tiers"):
            params["risk_level"] = risk_level.upper().replace(" ", "_")
        if segment and segment.lower() not in ("all", "all segments"):
            params["segment"] = segment
        payload = self.client.get("/api/customers", params=params)
        return CustomerListResponse.model_validate(payload or {})

    def get_customer_detail(self, customer_id: str) -> dict:
        return self.client.get(f"/api/customers/{customer_id}") or {}

    def get_customer_recommendations(self, customer_id: str, limit: int = 10) -> list[dict]:
        payload = self.client.get(
            "/api/recommendations",
            params={"customer_id": customer_id, "limit": limit},
        )
        return (payload or {}).get("items", [])

    def analyze_customer(self, customer_id: str) -> dict:
        return self.client.post(f"/api/customers/{customer_id}/analyze", timeout=30) or {}

    def batch_analyze_customers(self, customer_ids: list[str]) -> dict:
        return self.client.post(
            "/api/analysis/batch",
            json={"customer_ids": customer_ids[:100]},
            timeout=60,
        ) or {}

    def validate_dataset(self, filename: str, content: bytes) -> dict:
        return self.client.request(
            "POST",
            "/api/datasets/validate",
            files={"file": (filename, content, "text/csv")},
            timeout=30,
        ) or {}

    def upload_dataset(self, filename: str, content: bytes) -> dict:
        return self.client.request(
            "POST",
            "/api/datasets/upload",
            files={"file": (filename, content, "text/csv")},
            timeout=60,
        ) or {}

    def import_demo_dataset(self) -> dict:
        return self.client.post("/api/datasets/demo", timeout=60) or {}
