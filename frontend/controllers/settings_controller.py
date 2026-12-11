"""Controller coordinating Settings & Organization Governance Console."""
from dataclasses import dataclass, field
from typing import Any

from frontend.services.settings_service import SettingsService
from frontend.utils.exceptions import APIClientError, ForbiddenError, UnauthorizedError


@dataclass
class SettingsViewModel:
    health_ok: bool = False
    pending_notifications: int | None = None
    tenant_id: str = ""
    tenant_name: str = "Organization"
    tenant_industry: str = "Enterprise"
    active_threshold: float = 0.38
    mcia_weights: dict[str, float] = field(
        default_factory=lambda: {"money": 0.25, "time": 0.25, "relation": 0.25, "feasibility": 0.25}
    )
    llm_provider_configured: bool = False
    llm_enabled: bool = False
    llm_available: bool = False
    llm_model: str | None = None
    llm_fallback: str = "deterministic"
    llm_daily_limit: int = 50
    team_members: list[dict[str, Any]] = field(default_factory=list)
    team_access_restricted: bool = False
    action_library: list[dict[str, Any]] = field(default_factory=list)
    audit_logs: list[dict[str, Any]] = field(default_factory=list)
    error_message: str | None = None
    unauthorized: bool = False


class SettingsController:
    def __init__(self, service: SettingsService):
        self.service = service

    def load_settings_view(self) -> SettingsViewModel:
        vm = SettingsViewModel()

        try:
            health = self.service.get_health()
            vm.health_ok = health.get("status") == "ok"
        except APIClientError:
            vm.health_ok = False

        try:
            overview = self.service.get_dashboard_overview()
            vm.pending_notifications = overview.get("pending_recommendations")
        except APIClientError:
            vm.pending_notifications = None

        try:
            settings = self.service.get_settings()
            tenant = settings.get("tenant") or {}
            vm.tenant_id = str(tenant.get("id") or "")
            vm.tenant_name = str(tenant.get("name") or "Organization")
            vm.tenant_industry = str(tenant.get("industry") or "Enterprise")
            if settings.get("active_prediction_threshold") is not None:
                vm.active_threshold = float(settings["active_prediction_threshold"])
            raw_w = settings.get("mcia_weights") or {}
            vm.mcia_weights = {
                "money": float(raw_w.get("money", 0.25)),
                "time": float(raw_w.get("time", 0.25)),
                "relation": float(raw_w.get("relation", 0.25)),
                "feasibility": float(raw_w.get("feasibility", 0.25)),
            }
        except UnauthorizedError:
            vm.unauthorized = True
            return vm
        except APIClientError as exc:
            vm.error_message = str(exc)

        # Load LLM gateway settings (OWNER/ADMIN) or fall back to /api/agents/status
        try:
            llm = self.service.get_llm_settings()
            vm.llm_provider_configured = bool(llm.get("provider_configured"))
            vm.llm_enabled = bool(llm.get("enabled_for_tenant"))
            vm.llm_available = bool(llm.get("available"))
            vm.llm_model = llm.get("model")
            vm.llm_fallback = str(llm.get("fallback") or "deterministic")
            vm.llm_daily_limit = int(llm.get("daily_call_limit") or 50)
        except ForbiddenError:
            try:
                ag = self.service.get_agents_status()
                gw = ag.get("llm_gateway") or {}
                vm.llm_provider_configured = bool(gw.get("provider_configured"))
                vm.llm_enabled = bool(gw.get("enabled_for_tenant"))
                vm.llm_available = bool(gw.get("available"))
                vm.llm_model = gw.get("model")
                vm.llm_fallback = str(gw.get("fallback") or "deterministic")
            except APIClientError:
                pass
        except APIClientError:
            pass

        try:
            vm.team_members = self.service.list_tenant_users()
        except ForbiddenError:
            vm.team_access_restricted = True
        except APIClientError:
            vm.team_members = []

        try:
            vm.action_library = self.service.get_action_library()
        except APIClientError:
            vm.action_library = []

        try:
            vm.audit_logs = self.service.list_audit_logs(limit=15)
        except APIClientError:
            vm.audit_logs = []

        return vm

    def preview_reranking(
        self,
        actions: list[dict[str, Any]],
        *,
        money_pct: int,
        time_pct: int,
        relation_pct: int,
        feasibility_pct: int,
    ) -> list[dict[str, Any]]:
        """Re-rank real backend ACTION_LIBRARY items using exact backend M/T/R/F utility formula."""
        total = money_pct + time_pct + relation_pct + feasibility_pct
        if total <= 0 or not actions:
            return []
        w = {
            "money": money_pct / total,
            "time": time_pct / total,
            "relation": relation_pct / total,
            "feasibility": feasibility_pct / total,
        }
        ranked = []
        for act in actions:
            m = float(act.get("money", 0))
            t = float(act.get("time", 0))
            r = float(act.get("relation", 0))
            f = float(act.get("feasibility", 0))
            score = w["relation"] * r / 5.0 + w["feasibility"] * f / 5.0 - w["money"] * m / 5.0 - w["time"] * t / 5.0
            ranked.append(
                {
                    "id": act.get("id"),
                    "name": act.get("name", "Action"),
                    "mcia_score": round(score, 4),
                }
            )
        ranked.sort(key=lambda item: item["mcia_score"], reverse=True)
        return ranked

    def save_mcia_weights(self, money_pct: int, time_pct: int, relation_pct: int, feasibility_pct: int) -> tuple[bool, str]:
        total = money_pct + time_pct + relation_pct + feasibility_pct
        if total <= 0:
            return False, "At least one MCIA weight must be positive."
        payload = {
            "money": round(money_pct / total, 4),
            "time": round(time_pct / total, 4),
            "relation": round(relation_pct / total, 4),
            "feasibility": round(feasibility_pct / total, 4),
        }
        try:
            res = self.service.update_mcia_weights(payload)
            return True, res.get("note") or "MCIA decision weights saved."
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)

    def save_llm_settings(self, *, enabled: bool, daily_call_limit: int) -> tuple[bool, str]:
        try:
            self.service.update_llm_settings(enabled=enabled, daily_call_limit=daily_call_limit)
            return True, "Central LLM Gateway configuration updated."
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)

    def invite_member(
        self,
        *,
        email: str,
        full_name: str,
        password: str,
        roles: list[str],
    ) -> tuple[bool, str]:
        if not email.strip() or not full_name.strip() or len(password) < 10 or not roles:
            return False, "Provide email, full name, password (10+ characters), and at least one role."
        try:
            res = self.service.invite_tenant_user(
                email=email.strip(),
                full_name=full_name.strip(),
                password=password,
                roles=roles,
            )
            return True, f"Added member {res.get('email', email)}."
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)
