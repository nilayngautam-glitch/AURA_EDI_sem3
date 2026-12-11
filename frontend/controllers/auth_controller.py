"""Controller coordinating Landing & Authentication workflows."""
import json
from pathlib import Path
import re

from frontend.models.auth_models import AuthSessionResponse, LandingBenchmarkSummary
from frontend.services.auth_service import AuthService
from frontend.utils.exceptions import APIClientError


class AuthController:
    def __init__(self, service: AuthService):
        self.service = service

    def load_landing_summary(self) -> LandingBenchmarkSummary:
        summary = LandingBenchmarkSummary()
        try:
            health = self.service.get_health()
            summary.api_healthy = health.get("status") == "ok"
        except APIClientError:
            summary.api_healthy = False

        root = Path(__file__).resolve().parents[2]
        thresh_path = root / "ml" / "reports" / "threshold_evaluation.json"
        if thresh_path.exists():
            try:
                data = json.loads(thresh_path.read_text(encoding="utf-8"))
                summary.decision_threshold = f"{float(data.get('decision_threshold', 0.38)):.2f}"
                summary.capacity_pct = f"{int(round(float(data.get('capacity_rate', 0.2)) * 100))}%"
                held = data.get("held_out_test_metrics") or {}
                if held.get("specificity") is not None:
                    summary.specificity_pct = f"{float(held['specificity']) * 100:.1f}%"
            except Exception:
                pass

        models_path = root / "ml" / "reports" / "model_comparison.json"
        if models_path.exists():
            try:
                rows = json.loads(models_path.read_text(encoding="utf-8"))
                if isinstance(rows, list) and rows:
                    best = max(rows, key=lambda r: float(r.get("roc_auc") or 0.0))
                    summary.roc_auc = f"{float(best['roc_auc']):.3f}"
            except Exception:
                pass

        return summary

    def sign_in(
        self,
        *,
        email: str,
        password: str,
        tenant_id: str | None = None,
    ) -> tuple[AuthSessionResponse | None, list[dict] | None, str | None]:
        if not email.strip() or not password:
            return None, None, "Enter your work email and password."
        try:
            res = self.service.login(email=email, password=password, tenant_id=tenant_id)
            return res, None, None
        except APIClientError as exc:
            if exc.status_code == 409 and isinstance(exc.payload, dict):
                detail = exc.payload.get("detail") or {}
                if isinstance(detail, dict) and detail.get("tenants"):
                    return None, detail["tenants"], "This account belongs to multiple organizations. Select one and sign in again."
            return None, None, str(exc)

    def create_organization(
        self,
        *,
        full_name: str,
        email: str,
        password: str,
        organization_name: str,
        industry: str | None = None,
    ) -> tuple[AuthSessionResponse | None, str | None]:
        if not full_name.strip() or not organization_name.strip():
            return None, "Your full name and organization name are required."
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email.strip().lower()):
            return None, "Enter a valid work email address."
        if len(password) < 10:
            return None, "Password must contain at least 10 characters."
        try:
            res = self.service.signup(
                full_name=full_name,
                email=email,
                password=password,
                organization_name=organization_name,
                industry=industry,
            )
            return res, None
        except APIClientError as exc:
            return None, str(exc)
