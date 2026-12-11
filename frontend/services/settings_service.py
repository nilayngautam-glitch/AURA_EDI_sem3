"""Settings & Organization Governance service communicating strictly with FastAPI endpoints."""
from frontend.services.api_client import APIClient


class SettingsService:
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

    def get_llm_settings(self) -> dict:
        return self.client.get("/api/settings/llm") or {}

    def get_agents_status(self) -> dict:
        return self.client.get("/api/agents/status") or {}

    def update_llm_settings(self, *, enabled: bool, daily_call_limit: int) -> dict:
        return (
            self.client.put(
                "/api/settings/llm",
                json={"enabled": bool(enabled), "daily_call_limit": int(daily_call_limit)},
            )
            or {}
        )

    def list_tenant_users(self) -> list[dict]:
        payload = self.client.get("/api/tenant/users") or {}
        return payload.get("items", [])

    def invite_tenant_user(
        self,
        *,
        email: str,
        full_name: str,
        password: str,
        roles: list[str],
    ) -> dict:
        return (
            self.client.post(
                "/api/tenant/users",
                json={
                    "email": email,
                    "full_name": full_name,
                    "password": password,
                    "roles": roles,
                },
            )
            or {}
        )

    def get_action_library(self) -> list[dict]:
        payload = self.client.get("/api/actions")
        return payload if isinstance(payload, list) else []

    def list_audit_logs(self, *, limit: int = 20) -> list[dict]:
        payload = self.client.get("/api/audit", params={"limit": limit, "offset": 0}) or {}
        return payload.get("items", [])
