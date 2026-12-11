"""Validated Pydantic models for Agent Control Center matching FastAPI payloads."""
from typing import Any
from pydantic import BaseModel, Field


class AgentStatusItem(BaseModel):
    name: str
    mode: str = "deterministic"
    available: bool = True


class LLMGatewayStatus(BaseModel):
    provider_configured: bool = False
    enabled_for_tenant: bool = False
    available: bool = False
    model: str | None = None
    fallback: str = "deterministic"
    daily_call_limit: int = 50


class AnalysisRunSummary(BaseModel):
    run_id: str
    customer_id: str | None = None
    status: str = "unknown"
    created_at: str = ""
    completed_at: str | None = None


class AgentExecutionStep(BaseModel):
    agent: str
    status: str = "unknown"
    output: dict[str, Any] | list[Any] | None = None
    error: str | None = None
    started_at: str | None = None
    completed_at: str | None = None


class AnalysisRunDetail(BaseModel):
    run_id: str
    customer_id: str | None = None
    status: str = "unknown"
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: str = ""
    completed_at: str | None = None
    agent_executions: list[AgentExecutionStep] = Field(default_factory=list)
