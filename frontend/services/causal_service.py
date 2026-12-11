"""Causal Explorer service communicating strictly with existing FastAPI endpoints."""
from frontend.models.causal_models import CustomerEventsResponse, CustomerGraphResponse
from frontend.services.api_client import APIClient


class CausalService:
    def __init__(self, client: APIClient):
        self.client = client

    def get_health(self) -> dict:
        return self.client.get("/api/health", timeout=6) or {}

    def get_dashboard_overview(self) -> dict:
        return self.client.get("/api/dashboard/overview") or {}

    def list_customers(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        search: str | None = None,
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
        return self.client.get("/api/customers", params=params) or {}

    def get_customer_detail(self, customer_id: str) -> dict:
        return self.client.get(f"/api/customers/{customer_id}") or {}

    def get_customer_graph(self, customer_id: str, seed: int = 42) -> CustomerGraphResponse:
        payload = self.client.get(f"/api/customers/{customer_id}/graph", params={"seed": seed})
        return CustomerGraphResponse.model_validate(payload or {})

    def get_customer_events(self, customer_id: str, seed: int = 42) -> CustomerEventsResponse:
        payload = self.client.get(f"/api/customers/{customer_id}/events", params={"seed": seed})
        return CustomerEventsResponse.model_validate(payload or {})

    def get_ranked_actions(self, customer_id: str) -> list[dict]:
        payload = self.client.get("/api/actions", params={"customer_id": customer_id})
        return payload if isinstance(payload, list) else []

    def analyze_customer(self, customer_id: str) -> dict:
        return self.client.post(f"/api/customers/{customer_id}/analyze", timeout=30) or {}
