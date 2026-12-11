"""Controller coordinating Reports & Model Certification Portal."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from frontend.models.report_models import (
    ModelComparisonRow,
    ReportsOverview,
    ThresholdEvaluationReport,
)
from frontend.services.reports_service import ReportsService
from frontend.utils.exceptions import APIClientError, UnauthorizedError


@dataclass
class ReportsViewModel:
    health_ok: bool = False
    pending_notifications: int | None = None
    tenant_name: str = "Tenant Portfolio"
    overview: ReportsOverview = field(default_factory=ReportsOverview)
    models: list[ModelComparisonRow] = field(default_factory=list)
    threshold_report: ThresholdEvaluationReport = field(default_factory=ThresholdEvaluationReport)
    recommendations: list[dict[str, Any]] = field(default_factory=list)
    pdf_bytes: bytes | None = None
    pdf_error: str | None = None
    error_message: str | None = None
    unauthorized: bool = False


class ReportsController:
    def __init__(self, service: ReportsService):
        self.service = service

    def load_reports_view(self, *, fetch_pdf: bool = False) -> ReportsViewModel:
        vm = ReportsViewModel()

        try:
            health = self.service.get_health()
            vm.health_ok = health.get("status") == "ok"
        except APIClientError:
            vm.health_ok = False

        try:
            dash = self.service.get_dashboard_overview()
            vm.pending_notifications = dash.get("pending_recommendations")
        except APIClientError:
            vm.pending_notifications = None

        try:
            settings = self.service.get_settings()
            vm.tenant_name = (settings.get("tenant") or {}).get("name") or "Tenant Portfolio"
        except UnauthorizedError:
            vm.unauthorized = True
            return vm
        except APIClientError:
            pass

        try:
            vm.overview = self.service.get_reports_overview()
            vm.models = self.service.get_model_comparison()
            vm.threshold_report = self.service.get_threshold_report()
            vm.recommendations = self.service.list_recommendations(limit=200)
        except UnauthorizedError:
            vm.unauthorized = True
            return vm
        except APIClientError as exc:
            vm.error_message = str(exc)

        if fetch_pdf:
            try:
                vm.pdf_bytes = self.service.get_tenant_pdf()
            except APIClientError as exc:
                vm.pdf_error = str(exc)

        return vm

    def fetch_pdf_bytes(self) -> tuple[bytes | None, str | None]:
        try:
            return self.service.get_tenant_pdf(), None
        except APIClientError as exc:
            return None, str(exc)

    def build_model_comparison_csv(self, models: list[ModelComparisonRow]) -> str:
        rows = [m.model_dump() for m in models]
        return pd.DataFrame(rows).to_csv(index=False) if rows else ""

    def build_threshold_csv(self, report: ThresholdEvaluationReport) -> str:
        oof_path = Path(__file__).resolve().parents[2] / "ml" / "reports" / "threshold_analysis_oof.csv"
        if oof_path.exists():
            return oof_path.read_text(encoding="utf-8")
        ranking = (report.held_out_test_metrics or {}).get("ranking_metrics", [])
        if ranking:
            return pd.DataFrame(ranking).to_csv(index=False)
        return pd.DataFrame([report.held_out_test_metrics or {}]).to_csv(index=False)

    def build_recommendations_csv(self, recommendations: list[dict[str, Any]]) -> str:
        if not recommendations:
            return ""
        flat_rows = []
        for r in recommendations:
            mcia = r.get("mcia") or {}
            flat_rows.append(
                {
                    "id": r.get("id"),
                    "customer_id": r.get("customer_id"),
                    "risk_level": r.get("risk_level"),
                    "churn_probability": r.get("churn_probability"),
                    "action_id": r.get("action_id"),
                    "action_name": r.get("action_name"),
                    "mcia_score": mcia.get("mcia_score"),
                    "money": mcia.get("money"),
                    "time": mcia.get("time"),
                    "relation": mcia.get("relation"),
                    "feasibility": mcia.get("feasibility"),
                    "status": r.get("status"),
                    "created_at": r.get("created_at"),
                }
            )
        return pd.DataFrame(flat_rows).to_csv(index=False)
