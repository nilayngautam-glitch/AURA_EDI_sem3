"""Controller coordinating Federated Learning & Tenant Silo Console."""
from dataclasses import dataclass, field
from typing import Any

from frontend.models.federated_models import DatasetVersionItem, ModelReportItem
from frontend.services.federated_service import FederatedService
from frontend.utils.exceptions import APIClientError, ForbiddenError, UnauthorizedError


@dataclass
class FederatedViewModel:
    health_ok: bool = False
    pending_notifications: int | None = None
    tenant_id: str = ""
    tenant_name: str = "Tenant Node"
    tenant_industry: str = ""
    total_customers: int = 0
    scored_customers: int = 0
    model_version: str = "AURA-XGBoost"
    active_threshold: float = 0.5
    datasets: list[DatasetVersionItem] = field(default_factory=list)
    model_reports: list[ModelReportItem] = field(default_factory=list)
    threshold_report: dict[str, Any] = field(default_factory=dict)
    error_message: str | None = None
    unauthorized: bool = False


class FederatedController:
    def __init__(self, service: FederatedService):
        self.service = service

    def load_federated_view(self) -> FederatedViewModel:
        vm = FederatedViewModel()

        try:
            health = self.service.get_health()
            vm.health_ok = health.get("status") == "ok"
        except APIClientError:
            vm.health_ok = False

        try:
            overview = self.service.get_dashboard_overview()
            vm.pending_notifications = overview.get("pending_recommendations")
            vm.total_customers = int(overview.get("total_customers") or 0)
            vm.scored_customers = int(overview.get("scored_customers") or 0)
            if overview.get("model_version"):
                vm.model_version = str(overview["model_version"])
        except UnauthorizedError:
            vm.unauthorized = True
            return vm
        except APIClientError as exc:
            vm.error_message = str(exc)

        try:
            settings = self.service.get_settings()
            tenant = settings.get("tenant") or {}
            vm.tenant_id = str(tenant.get("id") or "")
            vm.tenant_name = str(tenant.get("name") or "Tenant Node")
            vm.tenant_industry = str(tenant.get("industry") or "")
            if settings.get("active_prediction_threshold") is not None:
                vm.active_threshold = float(settings["active_prediction_threshold"])
        except UnauthorizedError:
            vm.unauthorized = True
            return vm
        except APIClientError:
            pass

        try:
            vm.datasets = self.service.list_datasets()
        except APIClientError:
            vm.datasets = []

        try:
            vm.model_reports = self.service.get_model_reports()
        except APIClientError:
            vm.model_reports = []

        try:
            vm.threshold_report = self.service.get_threshold_report()
        except APIClientError:
            vm.threshold_report = {}

        return vm

    def run_local_scoring(self) -> tuple[bool, str]:
        try:
            res = self.service.run_batch_predictions()
            scored = int(res.get("scored", 0) or 0)
            return True, f"Local silo scoring complete: {scored:,} customer record(s) scored."
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)

    def import_demo_dataset(self) -> tuple[bool, str]:
        try:
            res = self.service.import_demo_dataset()
            rows = int(res.get("row_count", 0) or 0)
            return True, f"Imported {rows:,} demo customer records into isolated tenant silo."
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)

    def validate_csv(self, filename: str, content: bytes) -> tuple[bool, dict | str]:
        try:
            res = self.service.validate_dataset(filename, content)
            return True, res
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)

    def upload_csv(self, filename: str, content: bytes) -> tuple[bool, str]:
        try:
            res = self.service.upload_dataset(filename, content)
            rows = int(res.get("row_count", 0) or 0)
            return True, f"Imported {rows:,} customer records. Active model weights unchanged."
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)
