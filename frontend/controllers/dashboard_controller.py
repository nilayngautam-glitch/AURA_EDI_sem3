"""Controller coordinating Dashboard data, actions, and state."""
from dataclasses import dataclass, field
from frontend.models.dashboard_models import (
    AgentsStatusResponse,
    AuditActivityItem,
    DashboardOverview,
    HealthStatus,
)
from frontend.services.dashboard_service import DashboardService
from frontend.utils.exceptions import APIClientError, DataConsistencyError, UnauthorizedError
from frontend.utils.validators import validate_risk_distribution_sum


@dataclass
class DashboardViewModel:
    overview: DashboardOverview | None = None
    health: HealthStatus | None = None
    agents_status: AgentsStatusResponse | None = None
    customers: list[dict] = field(default_factory=list)
    customers_total: int = 0
    recommendations: list[dict] = field(default_factory=list)
    recent_audit: list[AuditActivityItem] = field(default_factory=list)
    error_message: str | None = None
    consistency_warning: str | None = None
    unauthorized: bool = False


class DashboardController:
    def __init__(self, service: DashboardService):
        self.service = service

    def load_dashboard(
        self,
        *,
        search: str | None = None,
        risk_filter: str = "all",
        sort_by: str = "prob",
        sort_desc: bool = True,
    ) -> DashboardViewModel:
        vm = DashboardViewModel()
        try:
            vm.overview = self.service.get_overview()
            vm.health = self.service.get_health()
            vm.agents_status = self.service.get_agents_status()

            backend_sort = "churn_probability" if sort_by == "prob" else "customer_id"
            cust_resp = self.service.get_customers(
                limit=25,
                offset=0,
                search=search or None,
                risk_level=risk_filter,
                sort_by=backend_sort,
                descending=sort_desc,
            )
            vm.customers = cust_resp.get("items", [])
            vm.customers_total = int(cust_resp.get("total", len(vm.customers)))

            rec_resp = self.service.get_recommendations(limit=50)
            vm.recommendations = rec_resp.get("items", [])
            vm.recent_audit = self.service.get_recent_audit(limit=6)

            if vm.overview is not None:
                dist = vm.overview.prediction_risk_distribution
                try:
                    validate_risk_distribution_sum(
                        {
                            "CRITICAL": dist.CRITICAL,
                            "HIGH": dist.HIGH,
                            "MEDIUM": dist.MEDIUM,
                            "LOW": dist.LOW,
                        },
                        vm.overview.analyzed_customers,
                    )
                except DataConsistencyError as exc:
                    vm.consistency_warning = str(exc)

        except UnauthorizedError as exc:
            vm.unauthorized = True
            vm.error_message = str(exc)
        except APIClientError as exc:
            vm.error_message = str(exc)

        return vm

    def run_scan_network(self, limit: int = 10) -> tuple[bool, str]:
        try:
            result = self.service.scan_network_batch(limit=limit)
            succeeded = result.get("succeeded", 0)
            failed = result.get("failed", 0)
            if succeeded == 0 and failed == 0:
                return True, "No customers available to scan."
            return True, f"Network scan completed: {succeeded} analyzed, {failed} failed."
        except APIClientError as exc:
            return False, f"Network scan failed: {exc}"

    def approve_recommendation(self, recommendation_id: str, note: str) -> tuple[bool, str]:
        try:
            result = self.service.approve_recommendation(recommendation_id, note)
            return True, result.get("message", "Recommendation approved.")
        except APIClientError as exc:
            return False, f"Approval failed: {exc}"

    def reject_recommendation(self, recommendation_id: str, note: str) -> tuple[bool, str]:
        try:
            result = self.service.reject_recommendation(recommendation_id, note)
            return True, result.get("message", "Recommendation rejected.")
        except APIClientError as exc:
            return False, f"Rejection failed: {exc}"

    def logout(self) -> None:
        try:
            self.service.logout()
        except APIClientError:
            pass
