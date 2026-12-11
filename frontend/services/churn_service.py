"""Churn History service communicating strictly with existing FastAPI endpoints."""
from frontend.models.churn_models import (
    AnalysisListResponse,
    AuditListResponse,
    InterventionListResponse,
    OutcomeCreateRequest,
    OutcomeCreateResponse,
    RecommendationListResponse,
    ReportsOverview,
)
from frontend.services.api_client import APIClient


class ChurnService:
    def __init__(self, client: APIClient):
        self.client = client

    def get_health(self) -> dict:
        return self.client.get("/api/health", timeout=6) or {}

    def get_reports_overview(self) -> ReportsOverview:
        payload = self.client.get("/api/reports/overview")
        return ReportsOverview.model_validate(payload or {})

    def list_audit(
        self,
        *,
        limit: int = 200,
        offset: int = 0,
        action: str | None = None,
    ) -> AuditListResponse:
        params: dict = {"limit": limit, "offset": offset}
        if action:
            params["action"] = action
        payload = self.client.get("/api/audit", params=params)
        return AuditListResponse.model_validate(payload or {})

    def list_analyses(self, *, limit: int = 200, offset: int = 0) -> AnalysisListResponse:
        payload = self.client.get("/api/analysis", params={"limit": limit, "offset": offset})
        return AnalysisListResponse.model_validate(payload or {})

    def get_analysis_detail(self, run_id: str) -> dict:
        return self.client.get(f"/api/analysis/{run_id}") or {}

    def get_agent_run(self, run_id: str) -> dict:
        return self.client.get(f"/api/agents/runs/{run_id}") or {}

    def list_recommendations(
        self,
        *,
        limit: int = 200,
        offset: int = 0,
        status: str | None = None,
        customer_id: str | None = None,
    ) -> RecommendationListResponse:
        params: dict = {"limit": limit, "offset": offset}
        if status and status != "All":
            params["status"] = status
        if customer_id:
            params["customer_id"] = customer_id
        payload = self.client.get("/api/recommendations", params=params)
        return RecommendationListResponse.model_validate(payload or {})

    def get_recommendation_detail(self, recommendation_id: str) -> dict:
        return self.client.get(f"/api/recommendations/{recommendation_id}") or {}

    def list_interventions(self, *, limit: int = 200, offset: int = 0) -> InterventionListResponse:
        payload = self.client.get("/api/interventions", params={"limit": limit, "offset": offset})
        return InterventionListResponse.model_validate(payload or {})

    def record_outcome(
        self,
        intervention_id: str,
        payload: OutcomeCreateRequest,
    ) -> OutcomeCreateResponse:
        res = self.client.post(
            f"/api/interventions/{intervention_id}/outcome",
            json=payload.model_dump(exclude_none=True),
            timeout=15,
        )
        return OutcomeCreateResponse.model_validate(res or {})
