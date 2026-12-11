"""Validated Pydantic models for Federated Learning & Tenant Dataset Console."""
from pydantic import BaseModel


class DatasetVersionItem(BaseModel):
    id: str = ""
    version: str | int = ""
    filename: str = ""
    row_count: int = 0
    created_at: str = ""


class ModelReportItem(BaseModel):
    model: str = ""
    roc_auc: float | None = None
    pr_auc: float | None = None
    f1: float | None = None
    precision: float | None = None
    recall: float | None = None
    threshold: float | None = None
