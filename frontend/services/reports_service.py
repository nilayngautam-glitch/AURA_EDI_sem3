"""Reports & Model Certification service communicating strictly with FastAPI endpoints."""
from frontend.models.report_models import (
    ModelComparisonRow,
    ReportsOverview,
    ThresholdEvaluationReport,
)
from frontend.services.api_client import APIClient


class ReportsService:
    def __init__(self, client: APIClient):
        self.client = client

    def get_health(self) -> dict:
        return self.client.get("/api/health", timeout=6) or {}

    def get_dashboard_overview(self) -> dict:
        return self.client.get("/api/dashboard/overview") or {}

    def get_settings(self) -> dict:
        return self.client.get("/api/settings") or {}

    def get_reports_overview(self) -> ReportsOverview:
        payload = self.client.get("/api/reports/overview") or {}
        return ReportsOverview.model_validate(payload)

    def get_model_comparison(self) -> list[ModelComparisonRow]:
        payload = self.client.get("/api/reports/models")
        if isinstance(payload, list):
            return [ModelComparisonRow.model_validate(item) for item in payload]
        return []

    def get_threshold_report(self) -> ThresholdEvaluationReport:
        payload = self.client.get("/api/reports/threshold") or {}
        return ThresholdEvaluationReport.model_validate(payload)

    def list_recommendations(self, *, limit: int = 200) -> list[dict]:
        payload = self.client.get("/api/recommendations", params={"limit": limit, "offset": 0}) or {}
        return payload.get("items", [])

    def get_tenant_pdf(self) -> bytes | None:
        data = self.client.get("/api/reports/tenant.pdf", raw=True, timeout=30)
        return data if isinstance(data, (bytes, bytearray)) else None
