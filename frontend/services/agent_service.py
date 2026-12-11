"""Agent Control Center service communicating strictly with FastAPI endpoints."""
from frontend.models.agent_models import (
    AgentStatusItem,
    AnalysisRunDetail,
    AnalysisRunSummary,
    LLMGatewayStatus,
)
from frontend.services.api_client import APIClient


class AgentService:
    def __init__(self, client: APIClient):
        self.client = client

    def get_health(self) -> dict:
        return self.client.get("/api/health", timeout=6) or {}

    def get_dashboard_overview(self) -> dict:
        return self.client.get("/api/dashboard/overview") or {}

    def get_agents_status(self) -> tuple[list[AgentStatusItem], LLMGatewayStatus]:
        payload = self.client.get("/api/agents/status") or {}
        agents = [AgentStatusItem.model_validate(a) for a in payload.get("agents", [])]
        llm = LLMGatewayStatus.model_validate(payload.get("llm_gateway") or {})
        return agents, llm

    def get_llm_settings(self) -> LLMGatewayStatus:
        payload = self.client.get("/api/settings/llm") or {}
        return LLMGatewayStatus.model_validate(payload)

    def update_llm_settings(self, *, enabled: bool, daily_call_limit: int) -> dict:
        return (
            self.client.put(
                "/api/settings/llm",
                json={"enabled": bool(enabled), "daily_call_limit": int(daily_call_limit)},
            )
            or {}
        )

    def list_analyses(self, *, limit: int = 50, offset: int = 0) -> tuple[int, list[AnalysisRunSummary]]:
        payload = self.client.get("/api/analysis", params={"limit": limit, "offset": offset}) or {}
        total = int(payload.get("total", 0) or 0)
        items = [AnalysisRunSummary.model_validate(item) for item in payload.get("items", [])]
        return total, items

    def get_analysis_detail(self, run_id: str) -> AnalysisRunDetail:
        payload = self.client.get(f"/api/analysis/{run_id}") or {}
        return AnalysisRunDetail.model_validate(payload)

    def list_customers(self, *, limit: int = 100, offset: int = 0) -> list[dict]:
        payload = self.client.get(
            "/api/customers",
            params={"limit": limit, "offset": offset, "sort_by": "churn_probability", "descending": True},
        ) or {}
        return payload.get("items", [])

    def trigger_customer_analysis(self, customer_id: str) -> dict:
        return self.client.post(f"/api/customers/{customer_id}/analyze", timeout=30) or {}
