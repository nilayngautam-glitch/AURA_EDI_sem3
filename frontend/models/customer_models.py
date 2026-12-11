"""Validated customer models matching AURA FastAPI responses."""
from pydantic import BaseModel, Field


class CustomerListResponse(BaseModel):
    total: int = 0
    items: list[dict] = Field(default_factory=list)
    limit: int = 25
    offset: int = 0
    sort_by: str = "customer_id"
    descending: bool = False


class DatasetValidationReport(BaseModel):
    valid: bool = False
    row_count: int = 0
    column_count: int = 0
    errors: list[dict] = Field(default_factory=list)
    target_present: bool = False
    churned_labels: int | None = None
