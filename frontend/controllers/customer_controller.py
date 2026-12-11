"""Controller coordinating Customers directory, quick drawer, batch analysis, and dataset import."""
from dataclasses import dataclass, field
from frontend.models.customer_models import CustomerListResponse
from frontend.models.dashboard_models import DashboardOverview
from frontend.services.customer_service import CustomerService
from frontend.utils.exceptions import APIClientError, UnauthorizedError


@dataclass
class CustomersViewModel:
    overview: DashboardOverview | None = None
    customers_page: CustomerListResponse = field(default_factory=CustomerListResponse)
    segments: list[str] = field(default_factory=list)
    selected_detail: dict | None = None
    selected_recommendations: list[dict] = field(default_factory=list)
    error_message: str | None = None
    unauthorized: bool = False


class CustomerController:
    def __init__(self, service: CustomerService):
        self.service = service

    def load_customers_view(
        self,
        *,
        limit: int = 25,
        offset: int = 0,
        search: str | None = None,
        risk_level: str | None = None,
        segment: str | None = None,
        sort_by: str = "customer_id",
        descending: bool = False,
        selected_customer_id: str | None = None,
    ) -> CustomersViewModel:
        vm = CustomersViewModel()
        try:
            vm.overview = self.service.get_overview()
            vm.segments = [s["segment"] for s in (vm.overview.segment_distribution or []) if s.get("segment")]
            vm.customers_page = self.service.list_customers(
                limit=limit,
                offset=offset,
                search=search,
                risk_level=risk_level,
                segment=segment,
                sort_by=sort_by,
                descending=descending,
            )

            target_id = selected_customer_id
            if not target_id and vm.customers_page.items:
                target_id = vm.customers_page.items[0].get("customer_id")

            if target_id:
                try:
                    vm.selected_detail = self.service.get_customer_detail(target_id)
                    vm.selected_recommendations = self.service.get_customer_recommendations(target_id)
                except APIClientError:
                    vm.selected_detail = None
                    vm.selected_recommendations = []

        except UnauthorizedError as exc:
            vm.unauthorized = True
            vm.error_message = str(exc)
        except APIClientError as exc:
            vm.error_message = str(exc)

        return vm

    def run_single_analysis(self, customer_id: str) -> tuple[bool, str]:
        try:
            res = self.service.analyze_customer(customer_id)
            status = res.get("status", "submitted")
            return True, f"5-Agent workflow for {customer_id}: {status}"
        except APIClientError as exc:
            return False, f"Analysis failed for {customer_id}: {exc}"

    def run_batch_analysis(self, customer_ids: list[str]) -> tuple[bool, str]:
        if not customer_ids:
            return False, "Select at least one customer account to analyze."
        try:
            res = self.service.batch_analyze_customers(customer_ids)
            succeeded = int(res.get("succeeded", 0))
            failed = int(res.get("failed", 0))
            return True, f"Batch 5-Agent analysis complete: {succeeded} succeeded, {failed} failed."
        except APIClientError as exc:
            return False, f"Batch analysis failed: {exc}"

    def validate_csv(self, filename: str, content: bytes) -> tuple[bool, dict | str]:
        try:
            return True, self.service.validate_dataset(filename, content)
        except APIClientError as exc:
            return False, str(exc)

    def upload_csv(self, filename: str, content: bytes) -> tuple[bool, dict | str]:
        try:
            return True, self.service.upload_dataset(filename, content)
        except APIClientError as exc:
            return False, str(exc)

    def import_demo(self) -> tuple[bool, dict | str]:
        try:
            return True, self.service.import_demo_dataset()
        except APIClientError as exc:
            return False, str(exc)
