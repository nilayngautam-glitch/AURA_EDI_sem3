"""Validated Pydantic models for Reports & Model Certification Portal."""
from typing import Any
from pydantic import BaseModel, Field


class ReportsOverview(BaseModel):
    customers: int = 0
    analysis_runs: int = 0
    recommendations: int = 0
    simulated_executions: int = 0
    recorded_outcomes: dict[str, int] = Field(default_factory=dict)
    recommendation_status_distribution: dict[str, int] = Field(default_factory=dict)
    retention_claim: str = ""


class ModelComparisonRow(BaseModel):
    model: str = ""
    accuracy: float = 0.0
    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0
    roc_auc: float = 0.0
    pr_auc: float = 0.0
    threshold: float = 0.5
    validation_roc_auc: float | None = None


class ThresholdEvaluationReport(BaseModel):
    selected_model: str = "xgboost"
    selection_data: str = ""
    capacity_rate: float = 0.2
    decision_threshold: float = 0.38
    backend_active_threshold: float = 0.38
    active_threshold_source: str = ""
    selection_rationale: str = ""
    oof_selected_threshold_metrics: dict[str, Any] = Field(default_factory=dict)
    held_out_test_metrics: dict[str, Any] = Field(default_factory=dict)
    probability_calibration: dict[str, Any] = Field(default_factory=dict)
