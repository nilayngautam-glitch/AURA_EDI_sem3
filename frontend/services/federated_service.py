"""Federated Learning & Tenant Dataset service communicating strictly with FastAPI endpoints."""
from frontend.models.federated_models import DatasetVersionItem, ModelReportItem
from frontend.services.api_client import APIClient


class FederatedService:
    def __init__(self, client: APIClient):
        self.client = client

    def get_health(self) -> dict:
        return self.client.get("/api/health", timeout=6) or {}

    def get_dashboard_overview(self) -> dict:
        return self.client.get("/api/dashboard/overview") or {}

    def get_settings(self) -> dict:
        return self.client.get("/api/settings") or {}

    def list_datasets(self) -> list[DatasetVersionItem]:
        payload = self.client.get("/api/datasets") or {}
        return [DatasetVersionItem.model_validate(item) for item in payload.get("items", [])]

    def import_demo_dataset(self) -> dict:
        return self.client.post("/api/datasets/demo", timeout=60) or {}

    def validate_dataset(self, filename: str, content: bytes) -> dict:
        return (
            self.client.post(
                "/api/datasets/validate",
                files={"file": (filename, content, "text/csv")},
                timeout=45,
            )
            or {}
        )

    def upload_dataset(self, filename: str, content: bytes) -> dict:
        return (
            self.client.post(
                "/api/datasets/upload",
                files={"file": (filename, content, "text/csv")},
                timeout=90,
            )
            or {}
        )

    def run_batch_predictions(self) -> dict:
        return self.client.post("/api/predictions", timeout=60) or {}

    def get_model_reports(self) -> list[ModelReportItem]:
        payload = self.client.get("/api/reports/models")
        if isinstance(payload, list):
            return [ModelReportItem.model_validate(item) for item in payload]
        return []

    def get_threshold_report(self) -> dict:
        return self.client.get("/api/reports/threshold") or {}
