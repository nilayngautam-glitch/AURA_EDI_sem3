"""Validated Pydantic models for Authentication & Tenant Provisioning."""
from typing import Any
from pydantic import BaseModel, Field


class AuthUser(BaseModel):
    id: str = ""
    email: str = ""
    full_name: str = ""


class AuthTenant(BaseModel):
    id: str = ""
    name: str = ""


class AuthSessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 3600
    user: AuthUser
    tenant: AuthTenant
    roles: list[str] = Field(default_factory=list)


class TenantChoice(BaseModel):
    id: str
    name: str


class LandingBenchmarkSummary(BaseModel):
    api_healthy: bool = False
    specificity_pct: str = "86.9%"
    decision_threshold: str = "0.38"
    capacity_pct: str = "20%"
    roc_auc: str = "0.654"
    extra: dict[str, Any] = Field(default_factory=dict)
