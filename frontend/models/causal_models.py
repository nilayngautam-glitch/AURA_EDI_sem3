"""Validated Pydantic models for Causal Explorer matching AURA FastAPI & NetworkX graph payloads."""
from typing import Any
from pydantic import BaseModel, Field


class GraphNode(BaseModel):
    id: str
    kind: str
    provenance: str | None = None
    event_type: str | None = None
    timestamp: str | None = None


class GraphEdge(BaseModel):
    source: str
    target: str
    relation: str = ""


class CustomerGraphResponse(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    provenance: str = ""


class SimulatedEventItem(BaseModel):
    event_id: str
    customer_id: str
    event_type: str
    timestamp: str
    payload: dict[str, Any] = Field(default_factory=dict)
    indicator: str | None = None
    severity: str | None = None
    source: str = ""
    provenance: str = ""


class CustomerEventsResponse(BaseModel):
    items: list[SimulatedEventItem] = Field(default_factory=list)
    count: int = 0
    provenance: str = ""


class NodeMetrics(BaseModel):
    node_id: str
    label: str
    kind: str
    degree: int = 0
    degree_centrality: float = 0.0
    betweenness_centrality: float = 0.0
    neighbors: list[str] = Field(default_factory=list)
    provenance: str | None = None
    event_type: str | None = None
    timestamp: str | None = None
    indicator_feature: str | None = None
    feature_value: Any = None


class GraphTopologySummary(BaseModel):
    node_count: int = 0
    edge_count: int = 0
    event_count: int = 0
    indicator_count: int = 0
    density: float = 0.0
    top_indicator_node: str | None = None
    top_indicator_label: str | None = None
    top_indicator_degree: float | None = None
    has_edge_weights: bool = False
    networkx_version: str = ""
