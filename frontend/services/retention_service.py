"""Retention Actions (MCIA) service communicating strictly with FastAPI endpoints."""
from frontend.models.retention_models import InterventionItem, RecommendationItem
from frontend.services.api_client import APIClient


class RetentionService:
    def __init__(self, client: APIClient):
        self.client = client

    def get_health(self) -> dict:
        return self.client.get("/api/health", timeout=6) or {}

    def get_dashboard_overview(self) -> dict:
        return self.client.get("/api/dashboard/overview") or {}

    def get_settings(self) -> dict:
        return self.client.get("/api/settings") or {}

    def update_mcia_weights(self, weights: dict[str, float]) -> dict:
        return self.client.put("/api/settings/mcia", json=weights) or {}

    def list_recommendations(
        self,
        *,
        limit: int = 200,
        offset: int = 0,
        status: str | None = None,
        customer_id: str | None = None,
    ) -> tuple[int, list[RecommendationItem]]:
        params: dict = {"limit": limit, "offset": offset}
        if status:
            params["status"] = status
        if customer_id:
            params["customer_id"] = customer_id
        payload = self.client.get("/api/recommendations", params=params) or {}
        total = int(payload.get("total", 0) or 0)
        items = [RecommendationItem.model_validate(item) for item in payload.get("items", [])]
        return total, items

    def list_customers(self, *, limit: int = 200, offset: int = 0) -> list[dict]:
        payload = self.client.get("/api/customers", params={"limit": limit, "offset": offset}) or {}
        return payload.get("items", [])

    def list_interventions(self, *, limit: int = 200, offset: int = 0) -> list[InterventionItem]:
        payload = self.client.get("/api/interventions", params={"limit": limit, "offset": offset}) or {}
        return [InterventionItem.model_validate(item) for item in payload.get("items", [])]

    def approve_recommendation(self, recommendation_id: str, note: str | None = None) -> dict:
        return (
            self.client.post(
                f"/api/recommendations/{recommendation_id}/approve",
                json={"note": note},
                timeout=30,
            )
            or {}
        )

    def reject_recommendation(self, recommendation_id: str, note: str | None = None) -> dict:
        return (
            self.client.post(
                f"/api/recommendations/{recommendation_id}/reject",
                json={"note": note},
                timeout=30,
            )
            or {}
        )

    def record_outcome(
        self,
        intervention_id: str,
        *,
        outcome_status: str,
        customer_response: str | None = None,
        notes: str | None = None,
        follow_up_status: str | None = None,
    ) -> dict:
        return (
            self.client.post(
                f"/api/interventions/{intervention_id}/outcome",
                json={
                    "outcome_status": outcome_status,
                    "customer_response": customer_response,
                    "notes": notes,
                    "follow_up_status": follow_up_status,
                },
                timeout=15,
            )
            or {}
        )
