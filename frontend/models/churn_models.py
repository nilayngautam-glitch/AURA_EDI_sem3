"""Validated Pydantic models for Churn History & Activity Ledger matching FastAPI responses."""
from typing import Any, Literal
from pydantic import BaseModel, Field


class AuditLogItem(BaseModel):
    id: str
    action: str
    resource_type: str
    resource_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class AuditListResponse(BaseModel):
    total: int = 0
    items: list[AuditLogItem] = Field(default_factory=list)


class AnalysisRunItem(BaseModel):
    run_id: str
    customer_id: str | None = None
    status: str
    created_at: str
    completed_at: str | None = None


class AnalysisListResponse(BaseModel):
    total: int = 0
    items: list[AnalysisRunItem] = Field(default_factory=list)


class RecommendationItem(BaseModel):
    id: str
    customer_id: str | None = None
    risk_level: str = "NOT_ANALYZED"
    churn_probability: float | None = None
    analysis_run_id: str | None = None
    action_id: str
    action_name: str
    rationale: str = ""
    mcia: dict[str, Any] = Field(default_factory=dict)
    eligibility: str = ""
    status: str
    created_at: str


class RecommendationListResponse(BaseModel):
    total: int = 0
    items: list[RecommendationItem] = Field(default_factory=list)


class InterventionOutcomeItem(BaseModel):
    status: str
    feedback_at: str
    notes: str | None = None


class InterventionItem(BaseModel):
    execution_id: str
    recommendation_id: str
    customer_id: str | None = None
    action_name: str | None = None
    status: str
    simulated: bool = True
    result: dict[str, Any] = Field(default_factory=dict)
    executed_at: str
    outcomes: list[InterventionOutcomeItem] = Field(default_factory=list)


class InterventionListResponse(BaseModel):
    total: int = 0
    items: list[InterventionItem] = Field(default_factory=list)


class ReportsOverview(BaseModel):
    customers: int = 0
    analysis_runs: int = 0
    recommendations: int = 0
    simulated_executions: int = 0
    recorded_outcomes: dict[str, int] = Field(default_factory=dict)
    recommendation_status_distribution: dict[str, int] = Field(default_factory=dict)
    retention_claim: str = ""


class OutcomeCreateRequest(BaseModel):
    outcome_status: Literal["retained", "churned", "unknown", "no_response"]
    customer_response: str | None = None
    notes: str | None = None
    follow_up_status: str | None = None


class OutcomeCreateResponse(BaseModel):
    outcome_id: str
    outcome_status: str
    recorded_at: str
    note: str = ""


class LedgerEntry(BaseModel):
    """Normalized activity ledger entry derived strictly from real FastAPI records."""

    entry_id: str
    source_type: Literal["audit", "analysis", "recommendation", "intervention", "outcome"]
    category: str
    title: str
    status: str
    customer_id: str | None = None
    workflow_id: str | None = None
    recommendation_id: str | None = None
    execution_id: str | None = None
    timestamp: str
    actor: str | None = None
    event_hash: str | None = None
    summary: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)
