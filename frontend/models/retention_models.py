"""Validated Pydantic models for Retention Actions (MCIA) matching FastAPI payloads."""
from typing import Any
from pydantic import BaseModel, Field


class MCIAWeights(BaseModel):
    money: float = 0.25
    time: float = 0.25
    relation: float = 0.25
    feasibility: float = 0.25

    def normalized(self) -> dict[str, float]:
        raw = {
            "money": max(0.0, float(self.money)),
            "time": max(0.0, float(self.time)),
            "relation": max(0.0, float(self.relation)),
            "feasibility": max(0.0, float(self.feasibility)),
        }
        total = sum(raw.values())
        if total <= 0:
            return {"money": 0.25, "time": 0.25, "relation": 0.25, "feasibility": 0.25}
        return {k: v / total for k, v in raw.items()}


class MCIABreakdown(BaseModel):
    money: float = 0.0
    time: float = 0.0
    relation: float = 0.0
    feasibility: float = 0.0
    mcia_score: float = 0.0
    weights: dict[str, float] = Field(default_factory=dict)
    estimated_cost: float | None = None
    cost_currency: str | None = None


class RecommendationItem(BaseModel):
    id: str
    customer_id: str | None = None
    risk_level: str = "NOT_ANALYZED"
    churn_probability: float | None = None
    analysis_run_id: str | None = None
    action_id: str = ""
    action_name: str = "Retention Action"
    rationale: str | None = None
    mcia: MCIABreakdown = Field(default_factory=MCIABreakdown)
    eligibility: str | dict[str, Any] | None = None
    status: str = "pending_approval"
    created_at: str = ""


class InterventionItem(BaseModel):
    execution_id: str
    recommendation_id: str
    customer_id: str | None = None
    action_name: str | None = None
    status: str = ""
    simulated: bool = True
    result: dict[str, Any] = Field(default_factory=dict)
    executed_at: str = ""
    outcomes: list[dict[str, Any]] = Field(default_factory=list)


class EnrichedProposal(BaseModel):
    """Recommendation enriched with customer context and normalized MCIA dimensions."""
    id: str
    customer_id: str
    segment: str = "Unspecified"
    contract_type: str = "Unknown"
    monthly_charges: float | None = None
    risk_level: str = "NOT_ANALYZED"
    churn_probability: float | None = None
    analysis_run_id: str | None = None
    action_id: str = ""
    action_name: str = "Retention Action"
    rationale: str = ""
    rationale_provenance: str = "deterministic MCIA and eligibility rules"
    mcia_score: float = 0.0
    money_rating: float = 0.0
    time_rating: float = 0.0
    relation_rating: float = 0.0
    feasibility_rating: float = 0.0
    money_pct: int = 0
    time_pct: int = 0
    relation_pct: int = 0
    feasibility_pct: int = 0
    estimated_cost: float | None = None
    cost_currency: str = "USD"
    weights: dict[str, float] = Field(default_factory=dict)
    status: str = "pending_approval"
    created_at: str = ""
    outcomes: list[dict[str, Any]] = Field(default_factory=list)
