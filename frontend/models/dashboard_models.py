"""Validated dashboard data models matching AURA FastAPI responses."""
from pydantic import BaseModel, Field


class RiskDistribution(BaseModel):
    CRITICAL: int = 0
    HIGH: int = 0
    MEDIUM: int = 0
    LOW: int = 0

    @property
    def total(self) -> int:
        return self.CRITICAL + self.HIGH + self.MEDIUM + self.LOW


class DashboardOverview(BaseModel):
    total_customers: int = 0
    analyzed_customers: int = 0
    prediction_risk_distribution: RiskDistribution = Field(default_factory=RiskDistribution)
    pending_recommendations: int = 0
    approved_interventions: int = 0
    recommendation_status_distribution: dict[str, int] = Field(default_factory=dict)
    segment_distribution: list[dict] = Field(default_factory=list)
    recent_analysis_runs: list[dict] = Field(default_factory=list)
    recent_simulated_executions_7d: int = 0
    dataset_label_summary: dict = Field(default_factory=dict)
    mrr_total: float | None = None
    revenue_at_risk: float | None = None
    revenue_exposure_pct: float | None = None
    revenue_by_segment: list[dict] = Field(default_factory=list)
    retention_rate_pct: float | None = None
    trend_series: list[dict] = Field(default_factory=list)
    agent_operations: list[dict] = Field(default_factory=list)
    database: dict = Field(default_factory=dict)
    source: str = ""


class AgentStatusItem(BaseModel):
    name: str
    mode: str
    available: bool


class AgentsStatusResponse(BaseModel):
    agents: list[AgentStatusItem] = Field(default_factory=list)
    llm_gateway: dict = Field(default_factory=dict)


class HealthStatus(BaseModel):
    status: str = "unknown"
    model_available: bool = False
    database: dict = Field(default_factory=dict)


class AuditActivityItem(BaseModel):
    id: str
    action: str
    resource_type: str | None = None
    resource_id: str | None = None
    details: dict | None = None
    created_at: str
